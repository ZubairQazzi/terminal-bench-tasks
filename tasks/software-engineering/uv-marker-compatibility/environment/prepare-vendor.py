"""Expand each checksummed Cargo source archive as a Cargo directory source."""

import hashlib
import json
import sys
import tarfile
from pathlib import Path, PurePosixPath


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def expand(source, target):
    with tarfile.open(source, "r") as registry:
        checksums = json.load(registry.extractfile("registry/manifest.json"))
        for filename, checksum in sorted(checksums.items()):
            if PurePosixPath(filename).name != filename or not filename.endswith(".crate"):
                raise ValueError(filename)
            name = filename.removesuffix(".crate")
            tmp = target / (filename + ".tmp")
            with tmp.open("wb") as out:
                with registry.extractfile("registry/" + filename) as stream:
                    while block := stream.read(1024 * 1024):
                        out.write(block)
            if digest(tmp) != checksum:
                raise ValueError("Registry checksum mismatch: " + filename)
            directory = target / name
            directory.mkdir()
            files = {}
            with tarfile.open(tmp, "r:gz") as crate:
                for member in crate:
                    path = PurePosixPath(member.name)
                    if path.parts[0] != name or path.is_absolute() or ".." in path.parts:
                        raise ValueError(member.name)
                    if member.isdir():
                        continue
                    if not member.isfile():
                        raise ValueError("Unexpected crate entry: " + member.name)
                    rel = "/".join(path.parts[1:])
                    dest = directory / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    data = crate.extractfile(member).read()
                    dest.write_bytes(data)
                    dest.chmod(0o755 if member.mode & 0o111 else 0o644)
                    files[rel] = hashlib.sha256(data).hexdigest()
            (directory / ".cargo-checksum.json").write_text(
                json.dumps({"files": files, "package": checksum}, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            tmp.unlink()


if __name__ == "__main__":
    dest = Path(sys.argv[2])
    dest.mkdir(parents=True, exist_ok=True)
    expand(Path(sys.argv[1]), dest)
