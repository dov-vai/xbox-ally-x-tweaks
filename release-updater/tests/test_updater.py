import io
import json
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent / "py_modules"))

from release_updater import UpdaterError, files, github  # noqa: E402
from release_updater.updater import DAY, Updater  # noqa: E402


def theme(version, **extra):
    return {"theme.json": json.dumps({"name": "Float", "version": version}), "a.css": version, **extra}


def plugin(version, name="Tool"):
    return {
        "tool/plugin.json": json.dumps({"name": name}),
        "tool/package.json": json.dumps({"version": "1.0.0"}),  # never bumped, as some projects do
        "tool/dist/index.js": version,
    }


def make_zip(contents):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for name, text in contents.items():
            z.writestr(name, text)
    return data.getvalue()


def make_tar(contents):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as t:
        for name, text in contents.items():
            info = tarfile.TarInfo(name)
            info.size = len(text)
            t.addfile(info, io.BytesIO(text.encode()))
    return data.getvalue()


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.releases = []
        self.downloads = {}
        for name, fake in (("releases", self.fake_releases), ("download", self.fake_download)):
            patch = mock.patch.object(github, name, fake)
            patch.start()
            self.addCleanup(patch.stop)
        self.updater = self.start()

    def start(self):
        return Updater(self.home / "homebrew", self.home / "settings", self.home / "data")

    def fake_releases(self, repo, prerelease=False):
        return self.releases

    def fake_download(self, url, path, digest=None):
        Path(path).write_bytes(self.downloads[url])

    def release(self, tag, data, asset="package.zip"):
        url = f"{tag}/{asset}"
        self.downloads[url] = data
        self.releases.insert(0, {
            "tag": tag, "published": f"2026-01-{len(self.releases) + 1:02}", "url": "", "source": f"{tag}/source",
            "assets": [{"name": asset, "url": url, "digest": None}],
        })

    def install(self, path, contents):
        for name, text in contents.items():
            file = self.home / "homebrew" / path / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)

    def source(self):
        return self.updater.state()["sources"][0]

    @property
    def css(self):
        return self.home / "homebrew/themes/Float/a.css"

    def follow_theme(self):
        self.release("v1", make_zip(theme("v1", **{"old.css": "x"})))
        self.install("themes/Float", theme("v1", **{"old.css": "x", "config_USER.json": "mine"}))
        self.updater.add("a/float")

    def test_theme_updates_itself_and_keeps_settings(self):
        self.follow_theme()
        self.release("v2", make_zip(theme("v2")))
        self.updater.check()
        self.assertEqual(self.css.read_text(), "v2")
        self.assertEqual((self.css.parent / "config_USER.json").read_text(), "mine")
        self.assertFalse((self.css.parent / "old.css").exists())
        self.assertTrue(self.updater.take_notices()[0]["reload_themes"])
        self.assertEqual(self.updater.take_notices(), [])

    def test_edited_theme_needs_confirmation(self):
        self.follow_theme()
        self.css.write_text("edited")
        self.release("v2", make_zip(theme("v2")))
        self.updater.check()
        self.updater.check()
        self.assertEqual(self.css.read_text(), "edited")
        self.assertEqual(len(self.updater.take_notices()), 1)
        self.assertEqual(self.updater.update("theme:Float", True), {})
        self.assertEqual(self.css.read_text(), "v2")

    def test_rollback_sticks_until_the_next_release(self):
        self.follow_theme()
        self.release("v2", make_zip(theme("v2")))
        self.updater.check()
        (self.css.parent / "config_USER.json").write_text("changed")
        self.updater.rollback("theme:Float")
        self.updater.check()
        self.assertEqual(self.css.read_text(), "v1")
        self.assertEqual((self.css.parent / "config_USER.json").read_text(), "changed")
        self.assertEqual(self.source()["status"], "skipped")
        self.release("v3", make_zip(theme("v3")))
        self.updater.check()
        self.assertEqual(self.css.read_text(), "v3")

    def test_deleted_theme_is_not_reinstalled(self):
        self.follow_theme()
        files.remove(self.css.parent)
        self.release("v2", make_zip(theme("v2")))
        self.updater.check()
        self.assertFalse(self.css.exists())
        self.assertEqual(self.source()["status"], "missing")

    def test_auto_off_only_announces(self):
        self.follow_theme()
        self.updater.set_option("theme:Float", "auto", False)
        self.release("v2", make_zip(theme("v2")))
        self.updater.check()
        self.assertEqual(self.css.read_text(), "v1")
        self.assertEqual(len(self.updater.take_notices()), 1)

    def test_older_installed_theme_is_recognised(self):
        self.release("v1", make_zip(theme("v1")))
        self.release("v2", make_zip(theme("v2")))
        self.install("themes/Float", theme("v1"))
        self.updater.add("a/float")
        self.assertEqual(self.source()["current"], "v1")

    def test_failed_swap_restores_the_theme(self):
        self.follow_theme()
        self.release("v2", make_zip(theme("v2")))
        import os
        real = os.rename

        def rename(a, b):
            if Path(a).name == "work":
                raise OSError("no")
            real(a, b)

        with mock.patch("os.rename", rename), self.assertRaises(OSError):
            self.updater.update("theme:Float")
        self.assertEqual(self.css.read_text(), "v1")

    def test_one_broken_repo_does_not_stop_the_rest(self):
        self.follow_theme()
        broken = {**self.updater.data["sources"][0], "id": "theme:A", "name": "A", "repo": "a/broken"}
        self.updater.data["sources"].insert(0, broken)
        self.release("v2", make_zip(theme("v2")))
        real = github.releases

        def releases(repo, prerelease=False):
            if repo == "a/broken":
                raise UpdaterError("Not found on GitHub.")
            return real(repo, prerelease)

        with mock.patch.object(github, "releases", releases):
            self.updater.check()
        self.assertEqual(self.css.read_text(), "v2")
        self.assertEqual(self.source()["error"], "Not found on GitHub.")

    def test_offline_check_is_retried(self):
        self.follow_theme()
        with mock.patch.object(github, "releases", side_effect=UpdaterError("Couldn't reach GitHub.")):
            self.updater.check()
        self.assertTrue(self.updater.due())
        self.updater.check()
        self.assertFalse(self.updater.due())
        self.updater.data["last_check"] -= DAY
        self.assertTrue(self.updater.due())

    def test_repos_file_is_followed_once(self):
        self.release("v1", make_zip(theme("v1")))
        self.install("themes/Float", theme("v1"))
        self.updater.list.parent.mkdir(parents=True, exist_ok=True)
        self.updater.list.write_text("# mine\n\nnonsense\na/float  # theme\nhttps://github.com/A/Float\n")
        self.assertTrue(self.updater.due())
        self.updater.read_list()
        self.assertEqual([s["name"] for s in self.updater.state()["sources"]], ["Float"])
        self.assertEqual(self.updater.unread(), ["nonsense"])
        self.updater.remove("theme:Float")
        self.updater = self.start()
        self.updater.read_list()
        self.assertEqual(self.updater.state()["sources"], [])

    def test_plugin_goes_through_decky(self):
        self.release("v1", make_tar(plugin("v1")), "tool.tar.gz")
        self.install("plugins", plugin("v1"))
        (self.home / "homebrew/plugins/tool").rename(self.home / "homebrew/plugins/Renamed")
        self.updater.add("a/tool")
        self.assertEqual(self.source()["status"], "current")
        self.release("v2", make_tar(plugin("v2")), "tool.tar.gz")
        self.updater.check()
        self.assertIn("v2", self.updater.take_notices()[0]["body"])

        request = self.updater.update("plugin:Tool")["install"]
        archive = request["artifact"].removeprefix("file://")
        self.assertEqual(request["hash"], files.file_hash(archive))
        # A cancelled or failed install isn't recorded as done.
        self.updater.reconcile()
        self.assertEqual(self.source()["status"], "available")

        zipfile.ZipFile(archive).extractall(self.home / "homebrew/plugins")
        self.updater = self.start()  # an update of this plugin itself restarts it
        self.updater.reconcile(starting=True)
        self.assertEqual(self.source()["current"], "v2")
        self.assertFalse(Path(archive).exists())

    def test_update_all(self):
        self.follow_theme()
        themes, self.releases = self.releases, []
        self.release("v1", make_zip(plugin("v1")), "tool.zip")
        self.install("plugins", plugin("v1"))
        self.updater.add("a/tool")
        self.release("v2", make_zip(plugin("v2")), "tool.zip")
        plugins, self.releases = self.releases, themes
        self.release("v2", make_zip(theme("v2")))
        for source in self.updater.data["sources"]:
            latest = (plugins if source["kind"] == "plugin" else self.releases)[0]
            source["latest"] = Updater.brief(latest)
        repos = {"a/tool": plugins, "a/float": self.releases}
        with mock.patch.object(github, "releases", lambda repo, prerelease=False: repos[repo]):
            result = self.updater.update_all()
            self.css.write_text("edited")
            self.release("v3", make_zip(theme("v3")))
            self.updater.get("theme:Float")["latest"] = Updater.brief(self.releases[0])
            again = self.updater.update_all()
        self.assertEqual([i["name"] for i in result["install"]], ["Tool"])
        self.assertEqual(result["confirm"], [])
        self.assertEqual(self.updater.get("theme:Float")["current"]["tag"], "v2")
        self.assertEqual(again["confirm"], ["Float"])

    def test_new_plugin_can_be_installed(self):
        self.release("v1", make_zip(plugin("v1")))
        self.updater.add("a/tool")
        self.assertEqual(self.source()["status"], "missing")
        self.assertEqual(self.updater.update("plugin:Tool")["install"]["type"], 0)

    def test_plugin_source_code_is_rejected(self):
        contents = plugin("v1")
        del contents["tool/dist/index.js"]
        self.release("v1", make_zip(contents))
        self.downloads["v1/source"] = make_zip(contents)
        with self.assertRaises(UpdaterError):
            self.updater.add("a/tool")

    def test_unsafe_archives_are_rejected(self):
        for data in (make_zip({"../evil": "x"}), make_tar({"/evil": "x"}), b"junk"):
            path = self.home / "archive"
            path.write_bytes(data)
            with self.assertRaises(UpdaterError):
                files.extract(path, self.home / "out")


class RepoTest(unittest.TestCase):
    def test_accepts_the_usual_forms(self):
        for text in ("a/b.c", "https://github.com/a/b.c", "github.com/a/b.c/releases/tag/v1", "git@github.com:a/b.c.git",
                     "git+https://github.com/a/b.c.git", "github:a/b.c", " https://github.com/a/b.c/#readme "):
            self.assertEqual(github.parse_repo(text), "a/b.c", text)

    def test_rejects_the_rest(self):
        for text in ("", "a", "https://gitlab.com/a/b", "a/..", "a b/c"):
            with self.assertRaises(UpdaterError, msg=text):
                github.parse_repo(text)


if __name__ == "__main__":
    unittest.main()
