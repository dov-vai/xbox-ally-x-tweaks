"""Tracks repos and updates what was installed from them. Knows nothing about Decky."""
import functools
import json
import os
import re
import shutil
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from . import UpdaterError, files, github
from .kinds import KINDS

DAY = 24 * 60 * 60
STORE = "https://plugins.deckbrew.xyz/plugins"
INSTALL, UPDATE = 0, 2  # Decky's install types


def locked(method):
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self.lock:
            self.busy = True
            try:
                return method(self, *args, **kwargs)
            finally:
                self.busy = False
                self.save()
    return wrapper


def number(version):
    """The part of a version or tag worth comparing: "v1.2.0" and "1.2.0" are the same."""
    match = re.search(r"\d.*", version or "")
    return match[0] if match else version


class Updater:
    def __init__(self, homebrew, settings_dir, runtime_dir, log=None):
        self.kinds = {kind.id: kind(homebrew) for kind in KINDS}
        self.path = Path(settings_dir) / "sources.json"
        self.list = Path(settings_dir) / "repos.txt"
        self.runtime = Path(runtime_dir)
        self.log = log
        self.lock = threading.RLock()
        self.busy = False
        self.notices = []
        self.data = {"last_check": 0, "sources": [], "listed": []}
        self.load()

    # State

    def load(self):
        try:
            self.data.update(json.loads(self.path.read_text()))
        except FileNotFoundError:
            pass
        except ValueError:
            # Keep the broken file for a look instead of overwriting it.
            self.path.replace(self.path.with_suffix(".broken"))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, indent=2))
        temp.replace(self.path)

    def get(self, source_id):
        for source in self.data["sources"]:
            if source["id"] == source_id:
                return source
        raise UpdaterError("That's no longer being followed.")

    def folder(self, source):
        return self.kinds[source["kind"]].dir / source["folder"]

    def status(self, source):
        if not self.folder(source).is_dir():
            return "missing"
        latest, current = source["latest"], source["current"]
        if current and latest["published"] <= current["published"]:
            return "current"
        return "skipped" if latest["tag"] == source["skip"] else "available"

    def state(self):
        shown = ("id", "repo", "kind", "name", "auto", "prerelease", "error")
        return {
            "busy": self.busy,
            "last_check": self.data["last_check"],
            "sources": [
                {
                    **{key: s[key] for key in shown},
                    "silent": self.kinds[s["kind"]].silent,
                    "status": self.status(s),
                    "current": s["current"] and s["current"]["tag"],
                    "latest": s["latest"]["tag"],
                    "url": s["latest"]["url"],
                    "backup": s["backup"] and (s["backup"]["tag"] or "the previous version"),
                }
                for s in list(self.data["sources"])
            ],
        }

    def notify(self, title, body, reload_themes=False):
        self.notices.append({"title": title, "body": body, "reload_themes": reload_themes})

    def take_notices(self):
        notices, self.notices = self.notices, []
        return notices

    # Releases

    def fetch(self, release, temp, kind=None, name=None):
        """Download a release and find the package in it: (kind, folder)."""
        kinds = [self.kinds[kind]] if kind else list(self.kinds.values())
        # Zips first, as projects that ship both make the zip for Decky.
        downloads = sorted(release["assets"], key=lambda a: not a["name"].lower().endswith(".zip"))[:4]
        downloads = [(a["url"], a["digest"], kinds) for a in downloads]
        downloads.append((release["source"], None, [k for k in kinds if k.from_source]))
        for i, (url, digest, candidates) in enumerate(downloads):
            if not candidates:
                continue
            archive, unpacked = Path(temp, f"{i}.archive"), Path(temp, str(i))
            github.download(url, archive, digest)
            files.extract(archive, unpacked)
            for candidate in candidates:
                root = candidate.find(unpacked, name)
                if root:
                    return candidate, root
        raise UpdaterError(f"Release {release['tag']} has no theme or plugin that can be installed.")

    def temp(self):
        self.runtime.mkdir(parents=True, exist_ok=True)
        return tempfile.TemporaryDirectory(dir=self.runtime, prefix="tmp-")

    @staticmethod
    def record(release, package_files):
        return {"tag": release["tag"], "published": release["published"], "files": package_files}

    # Following repos

    @locked
    def add(self, text):
        repo = github.parse_repo(text)
        releases = github.releases(repo)
        prerelease = not releases
        releases = releases or github.releases(repo, prerelease=True)
        if not releases:
            raise UpdaterError(f"{repo} has no releases to follow.")
        latest = releases[0]
        with self.temp() as temp:
            kind, root = self.fetch(latest, temp)
            info = kind.describe(root)
            folder = next((f for f, i in kind.installed().items() if i["name"] == info["name"]), None)
            source_id = f"{kind.id}:{info['name']}"
            if any(s["id"] == source_id for s in self.data["sources"]):
                raise UpdaterError(f"{info['name']} is already being followed.")
            current = self.identify(kind, folder, latest, root, releases) if folder else None
            if not folder:
                name = info["name"] if kind.silent or root.parent == Path(temp) else root.name
                folder = re.sub(r"[^\w .-]", "-", name).strip(" .") or repo.split("/")[1]
                if (kind.dir / folder).exists():
                    raise UpdaterError(f"A different {kind.id} already uses the folder {folder}.")
        self.data["sources"].append({
            "id": source_id, "repo": repo, "kind": kind.id, "name": info["name"], "folder": folder,
            "auto": True, "prerelease": prerelease, "latest": self.brief(latest), "current": current,
            "backup": None, "pending": None, "skip": None, "notified": None, "error": None,
        })
        self.data["sources"].sort(key=lambda s: (s["kind"], s["name"].lower()))
        return source_id

    def unread(self):
        """Lines of repos.txt that haven't been dealt with yet."""
        try:
            lines = [line.split("#")[0].strip() for line in self.list.read_text().splitlines()]
        except (OSError, UnicodeDecodeError):
            return []
        return [line for line in dict.fromkeys(lines) if line and line not in self.data["listed"]]

    @locked
    def read_list(self):
        """Follow the repos in repos.txt.

        Each line counts once, so a repo that's removed in the plugin stays removed.
        Lines that fail are tried again next time.
        """
        added, failed = [], []
        for line in self.unread():
            try:
                repo = github.parse_repo(line).lower()
                if not any(s["repo"].lower() == repo for s in self.data["sources"]):
                    added.append(self.get(self.add(line))["name"])
                self.data["listed"].append(line)
            except Exception as e:  # one bad line mustn't stop the others
                failed.append(line)
                if self.log:
                    self.log.warning(f"repos.txt: {line}: {e}")
        if added:
            self.notify("Now following", ", ".join(added))
        if failed:
            self.notify("Couldn't follow", ", ".join(failed))

    @staticmethod
    def brief(release):
        return {key: release[key] for key in ("tag", "published", "url")}

    def identify(self, kind, folder, latest, root, releases):
        """Work out which release is installed by comparing files.

        Version numbers alone aren't enough: some projects forget to bump them,
        and a matching number doesn't show whether the files were edited.
        """
        target = kind.dir / folder
        package_files = kind.package_files(root)
        if files.matches(target, package_files):
            return self.record(latest, package_files)
        version = kind.describe(target)["version"]
        for release in releases[1:]:
            if version and number(release["tag"]) == number(version):
                try:
                    with self.temp() as temp:
                        _, root = self.fetch(release, temp, kind.id)
                        package_files = kind.package_files(root)
                        if files.matches(target, package_files):
                            return self.record(release, package_files)
                except UpdaterError:
                    pass
                break
        return None

    @locked
    def remove(self, source_id):
        source = self.get(source_id)
        self.data["sources"].remove(source)
        files.remove(self.backup_dir(source))
        files.remove(self.staged_dir(source))

    @locked
    def set_option(self, source_id, option, value):
        if option not in ("auto", "prerelease"):
            raise UpdaterError("Unknown option.")
        source = self.get(source_id)
        if option == "prerelease":
            source["latest"] = self.brief(github.latest(source["repo"], bool(value)))
        source[option] = bool(value)

    def suggestions(self):
        """Installed packages that name their GitHub repo and that no store updates."""
        followed = {(s["kind"], s["folder"]) for s in self.data["sources"]}
        try:
            request = urllib.request.Request(STORE, headers=github.HEADERS)
            with urllib.request.urlopen(request, timeout=15, context=github._ssl_context()) as response:
                store = {p["name"]: {v["name"] for v in p["versions"]} for p in json.load(response)}
        except (OSError, ValueError, KeyError):
            store = {}
        found = []
        for kind in self.kinds.values():
            for folder, info in kind.installed().items():
                repo = kind.suggested_repo(kind.dir / folder)
                in_store = kind.id == "plugin" and info["version"] in store.get(info["name"], ())
                if repo and not in_store and (kind.id, folder) not in followed:
                    found.append({"name": info["name"], "kind": kind.id, "repo": repo})
        return found

    # Updating

    def due(self):
        # A clock that was set back shouldn't stop checks until it catches up.
        return bool(self.data["sources"] or self.unread()) and not 0 <= time.time() - self.data["last_check"] < DAY

    @locked
    def check(self):
        """Look for new releases. Themes are updated right away, the rest is announced."""
        self.read_list()
        reached = False
        for source in self.data["sources"]:
            try:
                source["error"] = None
                source["latest"] = self.brief(github.latest(source["repo"], source["prerelease"]))
                reached = True
                if self.status(source) != "available":
                    continue
                tag, name = source["latest"]["tag"], source["name"]
                if self.kinds[source["kind"]].silent and source["auto"]:
                    result = self.update(source["id"])
                    if not result.get("confirm"):
                        continue
                    body = f"{tag} is out. It needs your OK first."
                else:
                    body = f"{tag} is out."
                if source["notified"] != tag:
                    source["notified"] = tag
                    self.notify(f"{name} update", body)
            except UpdaterError as e:
                source["error"] = str(e)
            except Exception as e:  # one broken repo mustn't stop the others
                source["error"] = "Something went wrong. See the plugin's log."
                if self.log:
                    self.log.exception(f"{source['repo']}: {e}")
        if reached:
            self.data["last_check"] = time.time()

    @locked
    def update(self, source_id, force=False):
        """Install the latest release.

        Returns {"confirm": reason} if the user has to agree first,
        {"install": request} if Decky has to do the installing, and {} once done.
        """
        source = self.get(source_id)
        kind = self.kinds[source["kind"]]
        release = github.latest(source["repo"], source["prerelease"])
        source["latest"] = self.brief(release)
        target = self.folder(source)
        installed = target.is_dir()
        with self.temp() as temp:
            _, root = self.fetch(release, temp, kind.id, source["name"])
            if kind.describe(root)["name"] != source["name"]:
                raise UpdaterError("The project was renamed. Remove it here and add it again.")
            kind.check(root)
            new = self.record(release, kind.package_files(root))
            if installed and files.matches(target, new["files"]):
                self.finish(source, new)
                return {}
            if installed and not force:
                if not source["current"]:
                    return {"confirm": "The installed files don't match any known release, so they may "
                                       "have been edited. Updating replaces them."}
                if not files.matches(target, source["current"]["files"]):
                    return {"confirm": "The installed files were edited. Updating replaces them."}
            if kind.silent:
                self.replace(source, kind, target, root, new)
                self.finish(source, new)
                self.notify(source["name"], f"{'Updated to' if installed else 'Installed'} {new['tag']}", True)
                return {}
            staged = self.staged_dir(source)
            files.remove(staged)
            staged.mkdir(parents=True)
            archive = staged / "package.zip"
            files.pack(root, archive, source["folder"])
        source["pending"] = new
        return {"install": {
            "artifact": f"file://{archive}",
            "name": source["name"],
            "version": new["tag"],
            "hash": files.file_hash(archive),
            "type": UPDATE if installed else INSTALL,
        }}

    @locked
    def update_all(self):
        """Update everything that has an update.

        Returns the installs for Decky, and the names left out because they need
        the user's OK first. A failure is kept as that source's error.
        """
        installs, confirm = [], []
        for source in self.data["sources"]:
            if self.status(source) != "available":
                continue
            try:
                result = self.update(source["id"])
            except UpdaterError as e:
                source["error"] = str(e)
                continue
            if result.get("install"):
                installs.append(result["install"])
            elif result.get("confirm"):
                confirm.append(source["name"])
        return {"install": installs, "confirm": confirm}

    def finish(self, source, record):
        source.update(current=record, pending=None, skip=None, error=None)

    def replace(self, source, kind, target, root, new):
        work = self.runtime / "work"
        old = source["current"]
        kind.apply(target, root, old and old["files"], new["files"], work)
        if not target.is_dir():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(work, target)
            return
        self.swap(source, target, work)
        source["backup"] = old or {"tag": "", "published": "", "files": {}}

    def swap(self, source, target, replacement):
        """Put replacement in place of target, and keep target as the backup."""
        aside = self.runtime / "aside"
        files.remove(aside)
        os.rename(target, aside)
        try:
            os.rename(replacement, target)
        except OSError:
            os.rename(aside, target)
            raise
        backup = self.backup_dir(source)
        files.remove(backup)
        backup.parent.mkdir(parents=True, exist_ok=True)
        os.rename(aside, backup)

    @locked
    def rollback(self, source_id):
        source = self.get(source_id)
        kind, backup, target = self.kinds[source["kind"]], self.backup_dir(source), self.folder(source)
        if not source["backup"] or not backup.is_dir() or not target.is_dir():
            raise UpdaterError("There's no previous version to go back to.")
        work = self.runtime / "work"
        files.remove(work)
        shutil.copytree(backup, work, symlinks=True)
        for name in kind.keep:
            if (target / name).is_file():
                shutil.copyfile(target / name, work / name)
        self.swap(source, target, work)
        undone, restored = source["current"], source["backup"]
        source.update(current=restored if restored["files"] else None, backup=undone, skip=undone["tag"])
        self.notify(source["name"], f"Went back to {restored['tag'] or 'the previous version'}", True)

    @locked
    def reconcile(self, starting=False):
        """See which handed-over installs went through.

        Compares files rather than trusting Decky's "finished" event, which also
        fires when an install fails. An update of this plugin itself is noticed
        at the next start.
        """
        for source in self.data["sources"]:
            if not source["pending"]:
                continue
            if files.matches(self.folder(source), source["pending"]["files"]):
                self.finish(source, source["pending"])
            elif not starting:
                continue
            source["pending"] = None
            files.remove(self.staged_dir(source))

    def clean(self):
        """Remove what an interrupted run left behind."""
        for path in self.runtime.glob("tmp-*"):
            files.remove(path)

    def _dir(self, parent, source):
        return self.runtime / parent / re.sub(r"[^\w.-]", "-", source["id"])

    def backup_dir(self, source):
        return self._dir("backups", source)

    def staged_dir(self, source):
        return self._dir("staged", source)
