"""Create a session report archive outside the recording directory."""
import os
import tempfile
import zipfile
from pathlib import Path


def export_session(path, destination):
    folder = Path(path).resolve().parent
    destination = Path(destination).resolve()
    if destination == folder or folder in destination.parents:
        raise ValueError("Save ZIP outside the recording folder")
    files = [p for p in sorted(folder.iterdir()) if not p.is_symlink() and p.is_file()
             and (p.suffix == ".jsonl" or p.name.endswith(".summary.json"))]
    if not files:
        raise ValueError("No report files")
    fd, name = tempfile.mkstemp(prefix=".charge05-", suffix=".zip", dir=destination.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(name, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for p in files:
                archive.write(p, p.name)
        os.link(name, destination)  # exclusive publication, never overwrite
    finally:
        os.unlink(name)
    return destination
