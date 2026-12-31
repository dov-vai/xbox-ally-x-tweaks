# Release Updater

A [Decky Loader](https://decky.xyz) plugin that keeps CSS Loader themes and Decky plugins up to date from their GitHub releases. It's for the ones that no store updates for you.

## Install

Needs Decky Loader and Node.js.

```bash
./install.sh
```

This restarts Decky Loader.

## Use

Open **Release Updater** in the Quick Access Menu and choose **Add a repo**. Type a GitHub link or `owner/name`, or pick one of the suggestions: things you've installed that name their own repo. It works out by itself whether the repo has a theme or a plugin.

To add several at once, list them in `~/homebrew/settings/release-updater/repos.txt`, one per line, and restart Decky Loader:

```
# Themes
andrefgneves/float

# Plugins
honjow/HueSync
```

Repos you later remove in the plugin stay removed, even if they're still in the file.

It checks for new releases once a day:

- **Themes** update by themselves. Your theme settings are kept, and you can go back to the previous version. You can turn automatic updates off for each theme.
- **Plugins** show a notification. Updating opens Decky's usual install prompt, because plugins can run as root.

If you've edited a theme's or plugin's files, it asks before replacing them.

Only follow repos you trust. Nobody reviews these releases for you.

## What a repo needs

A GitHub release with a `.zip` or `.tar.gz` that contains one theme (`theme.json`) or one built plugin (`plugin.json` and `dist/index.js`). For themes, the release's source code works too.

## Uninstall

```bash
./uninstall.sh
```

## How it works

It tells which release you have by comparing files, because some projects forget to change their version number. Downloads are checked against GitHub's checksum where there is one.

What it follows, and which release of each is installed, is in `~/homebrew/settings/release-updater/sources.json`.

To support another kind of package, add a class to [kinds.py](py_modules/release_updater/kinds.py). To run the tests: `npm test`.
