"""Archives and folders."""
import hashlib
import os
import shutil
import stat
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

from . import UpdaterError

MAX_UNPACKED = 1024 * 1024 * 1024


def _target(dest, name):
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        raise UpdaterError("The archive has unsafe file paths.")
    return dest.joinpath(*path.parts)


def _write(source, target, budget):
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "wb") as out:
        while chunk := source.read(1 << 20):
            budget -= len(chunk)
            if budget < 0:
                raise UpdaterError("The archive is too large.")
            out.write(chunk)
    return budget


def extract(archive, dest):
    """Unpack a zip or tar. Only plain files are accepted, and only inside dest."""
    dest = Path(dest)
    budget = MAX_UNPACKED
    try:
        if zipfile.is_zipfile(archive):
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    if info.is_dir() or info.filename.startswith("__MACOSX/"):
                        continue
                    if stat.S_ISLNK(info.external_attr >> 16):
                        raise UpdaterError("The archive contains links, which aren't supported.")
                    with z.open(info) as source:
                        budget = _write(source, _target(dest, info.filename), budget)
        else:
            with tarfile.open(archive, "r:*") as t:
                for member in t:
                    if member.isdir():
                        continue
                    if not member.isfile():
                        raise UpdaterError("The archive contains links, which aren't supported.")
                    budget = _write(t.extractfile(member), _target(dest, member.name), budget)
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, OSError) as e:
        raise UpdaterError("The archive couldn't be unpacked.") from e


def file_hash(path):
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            sha.update(chunk)
    return sha.hexdigest()


def tree(root):
    """Every file under root, as {relative path: sha256}."""
    root = Path(root)
    return {
        path.relative_to(root).as_posix(): file_hash(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def matches(root, files):
    """Whether root still holds exactly these files. Extra files are ignored."""
    try:
        return bool(files) and all(file_hash(Path(root, name)) == sha for name, sha in files.items())
    except OSError:
        return False


def pack(root, archive, folder):
    """Zip root so that it unpacks into the given folder name."""
    root = Path(root)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                z.write(path, f"{folder}/{path.relative_to(root).as_posix()}")


def remove(path):
    if os.path.lexists(path):
        shutil.rmtree(path)
