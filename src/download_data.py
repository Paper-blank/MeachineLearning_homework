"""Fetch UCI HAR #240 and verify its windowed signals and accompanying files."""
from __future__ import annotations

import hashlib
import io
import shutil
import tempfile
import urllib.request
import zipfile
import zlib
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
URL = ("https://archive.ics.uci.edu/static/public/240/"
       "human+activity+recognition+using+smartphones.zip")
OUTER_SHA256 = "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"
INNER_SHA256 = "2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0"
BLOCK = 1024 * 1024


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(BLOCK), b""):
            digest.update(block)
    return digest.hexdigest()


def obtain_archive() -> Path:
    target = DATA / "downloads" / "uci-har-240.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        if sha256_file(target) != OUTER_SHA256:
            raise ValueError(f"Cached archive differs from the pinned UCI release: {target}")
        return target

    with tempfile.TemporaryDirectory(dir=target.parent) as stage:
        downloaded = Path(stage) / "download.zip"
        with urllib.request.urlopen(URL, timeout=120) as response, downloaded.open("wb") as dst:
            shutil.copyfileobj(response, dst, length=BLOCK)
        if sha256_file(downloaded) != OUTER_SHA256:
            raise ValueError("UCI download has a different SHA-256 from the recorded release.")
        downloaded.replace(target)
    return target


def matches_original(path: Path, entry: zipfile.ZipInfo) -> bool:
    if path.stat().st_size != entry.file_size:
        return False
    crc = 0
    with path.open("rb") as file:
        for block in iter(lambda: file.read(BLOCK), b""):
            crc = zlib.crc32(block, crc)
    return crc == entry.CRC


def main() -> None:
    with zipfile.ZipFile(obtain_archive()) as outer:
        contents = outer.read("UCI HAR Dataset.zip")
    if hashlib.sha256(contents).hexdigest() != INNER_SHA256:
        raise ValueError("Unexpected inner UCI archive.")
    raw = DATA / "raw"
    raw.mkdir(exist_ok=True)
    count = 0
    with zipfile.ZipFile(io.BytesIO(contents)) as dataset:
        for entry in dataset.infolist():
            # Only the published text data and documentation, excluding macOS metadata.
            if not (entry.filename.startswith("UCI HAR Dataset/") and entry.filename.endswith(".txt")):
                continue
            dest = raw / entry.filename
            if dest.exists():
                if not matches_original(dest, entry):
                    raise ValueError(f"Existing file differs from UCI. Move it aside and rerun: {dest}")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
                    temp = Path(stage) / "entry.txt"
                    with dataset.open(entry) as src, temp.open("wb") as dst:
                        shutil.copyfileobj(src, dst, length=BLOCK)
                    temp.replace(dest)
            count += 1
    print(f"Verified {count} UCI text files in {raw / 'UCI HAR Dataset'}")


if __name__ == "__main__":
    main()
