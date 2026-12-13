"""Create a consistent report snapshot outside the recording directory."""
import os
import tempfile
import zipfile
from pathlib import Path


def snapshot_session(path):
    folder=Path(path).resolve().parent
    files=[(p,p.stat().st_size) for p in sorted(folder.iterdir())
           if not p.is_symlink() and p.is_file()
           and (p.suffix==".jsonl" or p.name.endswith(".summary.json"))]
    if not files:
        raise ValueError("No report files")
    return files


def export_session(path, destination, files=None):
    folder=Path(path).resolve().parent
    destination=Path(destination).resolve()
    if destination==folder or folder in destination.parents:
        raise ValueError("Save ZIP outside the recording folder")
    if files is None:
        files=snapshot_session(path)
    fd,name=tempfile.mkstemp(prefix=".charge05-",suffix=".zip",dir=destination.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(name,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for p,size in files:
                with p.open("rb") as source, archive.open(p.name,"w",force_zip64=True) as entry:
                    remaining=size
                    while remaining:
                        chunk=source.read(min(remaining,65536))
                        if not chunk:
                            raise OSError("Report shortened while exporting")
                        entry.write(chunk)
                        remaining-=len(chunk)
        os.link(name,destination)
    finally:
        os.unlink(name)
    return destination
