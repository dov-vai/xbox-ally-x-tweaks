"""GitHub releases: finding them and downloading their files."""
import hashlib
import json
import re
import ssl
import urllib.error
import urllib.request

from . import UpdaterError

API = "https://api.github.com"
HEADERS = {"User-Agent": "decky-release-updater", "X-GitHub-Api-Version": "2022-11-28"}
MAX_DOWNLOAD = 300 * 1024 * 1024
ARCHIVES = (".zip", ".tar.gz", ".tgz")

_REPO = re.compile(
    r"^(?:git\+)?(?:https?://|ssh://git@|git@|git://)?(?:www\.)?(?:github\.com[/:]|github:)?"
    r"([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+?)(?:\.git)?(?:[/#?].*)?$"
)


def parse_repo(text):
    """Turn a GitHub link or "owner/name" into "owner/name"."""
    match = _REPO.match((text or "").strip())
    if not match or match[2] in (".", ".."):
        raise UpdaterError("That isn't a GitHub repo. Use a link or owner/name.")
    return f"{match[1]}/{match[2]}"


def _ssl_context():
    # Decky's bundled Python doesn't know where the system certificates are.
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _open(url, accept):
    request = urllib.request.Request(url, headers={**HEADERS, "Accept": accept})
    try:
        return urllib.request.urlopen(request, timeout=30, context=_ssl_context())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise UpdaterError("Not found on GitHub.") from e
        if e.code in (403, 429):
            raise UpdaterError("GitHub's hourly request limit was reached. Try again later.") from e
        raise UpdaterError(f"GitHub returned error {e.code}.") from e
    except OSError as e:
        raise UpdaterError("Couldn't reach GitHub.") from e


def _simplify(release):
    return {
        "tag": release["tag_name"],
        "published": release["published_at"] or "",
        "url": release["html_url"],
        "assets": [
            {"name": a["name"], "url": a["browser_download_url"], "digest": a.get("digest")}
            for a in release["assets"]
            if a["name"].lower().endswith(ARCHIVES)
        ],
        "source": release["zipball_url"],
    }


def releases(repo, prerelease=False):
    """Recent releases, newest first."""
    with _open(f"{API}/repos/{repo}/releases?per_page=30", "application/vnd.github+json") as response:
        found = json.load(response)
    found = [r for r in found if not r["draft"] and (prerelease or not r["prerelease"])]
    return sorted(map(_simplify, found), key=lambda r: r["published"], reverse=True)


def latest(repo, prerelease=False):
    found = releases(repo, prerelease)
    if not found:
        raise UpdaterError(f"{repo} has no releases to follow.")
    return found[0]


def download(url, path, digest=None):
    sha = hashlib.sha256()
    size = 0
    try:
        with _open(url, "*/*") as response, open(path, "wb") as out:
            while chunk := response.read(1 << 20):
                size += len(chunk)
                if size > MAX_DOWNLOAD:
                    raise UpdaterError("The download is too large.")
                sha.update(chunk)
                out.write(chunk)
    except OSError as e:
        raise UpdaterError("The download failed.") from e
    if digest and digest.startswith("sha256:") and digest[7:] != sha.hexdigest():
        raise UpdaterError("The download doesn't match GitHub's checksum.")
