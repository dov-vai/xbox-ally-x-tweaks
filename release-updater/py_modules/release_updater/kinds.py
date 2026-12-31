"""The kinds of thing that can be updated.

To support another kind, subclass Kind and add it to KINDS.
"""
import json
import re
import shutil
from pathlib import Path

from . import UpdaterError, files
from .github import parse_repo


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


class Kind:
    id = ""
    manifest = ""            # the file that identifies a package of this kind
    subdir = ""              # where packages live under ~/homebrew
    keep = ()                # the user's own files, never taken from a release
    from_source = False      # whether GitHub's source archive is usable as a package
    silent = False           # whether updates can be applied without a prompt

    def __init__(self, homebrew):
        self.homebrew = Path(homebrew)
        self.dir = self.homebrew / self.subdir

    def describe(self, root):
        """Name and version of the package in root, or None if it isn't one."""
        raise NotImplementedError

    def check(self, root):
        """Raise UpdaterError if the package in root can't work here."""

    def suggested_repo(self, root):
        """The GitHub repo the package says it comes from, if any."""

    def installed(self):
        """{folder: {name, version}} for everything installed."""
        found = {}
        if self.dir.is_dir():
            for path in sorted(self.dir.iterdir()):
                info = self.describe(path) if path.is_dir() else None
                if info:
                    found[path.name] = info
        return found

    def find(self, root, name=None):
        """The package folder inside an unpacked archive, or None."""
        roots = [p.parent for p in Path(root).rglob(self.manifest) if self.describe(p.parent)]
        if name:
            roots = [r for r in roots if self.describe(r)["name"] == name] or roots
        if not roots:
            return None
        depth = min(len(r.parts) for r in roots)
        roots = [r for r in roots if len(r.parts) == depth]
        if len(roots) > 1:
            raise UpdaterError("The release contains more than one package.")
        return roots[0]

    def package_files(self, root):
        return {name: sha for name, sha in files.tree(root).items() if name not in self.keep}


class Theme(Kind):
    id = "theme"
    manifest = "theme.json"
    subdir = "themes"
    keep = ("config_USER.json", "config_ROOT.json")
    from_source = True
    silent = True

    def describe(self, root):
        data = read_json(root / self.manifest)
        if not data.get("name"):
            return None
        return {"name": data["name"], "version": str(data.get("version", ""))}

    def check(self, root):
        needed = read_json(root / self.manifest).get("manifest_version", 1)
        try:
            source = (self.homebrew / "plugins/SDH-CssLoader/css_theme.py").read_text()
            supported = int(re.search(r"^CSS_LOADER_VER\s*=\s*(\d+)", source, re.M)[1])
        except (OSError, TypeError):
            return
        if isinstance(needed, int) and needed > supported:
            raise UpdaterError("This version needs a newer CSS Loader.")

    def suggested_repo(self, root):
        data = read_json(root / self.manifest)
        # Themes with an id came from the CSS Loader store, which updates them itself.
        link = re.search(r"github\.com/[\w-]+/[\w.-]*\w", str(data.get("description", "")))
        return None if data.get("id") or not link else parse_repo(link[0])

    def apply(self, target, package, old_files, new_files, work):
        """Build the updated theme in work. Files that aren't the release's are carried over."""
        files.remove(work)
        work.parent.mkdir(parents=True, exist_ok=True)
        if target.is_dir():
            shutil.copytree(target, work, symlinks=True)
        else:
            work.mkdir()
        for name in set(old_files or ()) - set(new_files):
            (work / name).unlink(missing_ok=True)
        for name in new_files:
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(package / name, work / name)


class Plugin(Kind):
    id = "plugin"
    manifest = "plugin.json"
    subdir = "plugins"

    def describe(self, root):
        name = read_json(root / self.manifest).get("name")
        # Without a built frontend it's source code, which Decky can't load.
        if not name or not (root / "dist/index.js").is_file():
            return None
        return {"name": name, "version": str(read_json(root / "package.json").get("version", ""))}

    def suggested_repo(self, root):
        repo = read_json(root / "package.json").get("repository")
        repo = repo.get("url") if isinstance(repo, dict) else repo
        try:
            # A bare "owner/name" is GitHub's; other hosts always have a full link.
            if not repo or ("://" in repo and "github.com" not in repo):
                return None
            return parse_repo(repo)
        except UpdaterError:
            return None


KINDS = (Plugin, Theme)
