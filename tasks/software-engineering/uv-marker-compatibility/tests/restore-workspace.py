"""Restore a source tree as an unprivileged user inside an empty Linux directory."""
import os
import shutil
import sys
import tarfile
from pathlib import Path, PurePosixPath


class InvalidSubmission(ValueError):
    """A verified archive contains an unsupported submitted entry."""


def within(root, path):
    if not path.resolve().is_relative_to(root):
        raise InvalidSubmission(f"Source archive path leaves the submission directory: {path}")


def restore(stream, directory):
    root = directory.resolve(strict=True)
    if os.geteuid() == 0 or any(root.iterdir()):
        raise ValueError("Extraction requires an empty unprivileged submission directory")
    symlinks = []
    hardlinks = []
    found = set()
    with tarfile.open(fileobj=stream, mode="r|*") as archive:
        for member in archive:
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts or name in found:
                raise InvalidSubmission(f"Unexpected source archive name: {member.name}")
            found.add(name)
            target = root / name
            if target == root and member.isdir():
                continue
            within(root, target.parent)
            if any(p.is_symlink() for p in target.parents if p.is_relative_to(root)):
                raise InvalidSubmission(f"Member has a symlink parent: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            if member.isdir():
                target.mkdir(exist_ok=True)
            elif member.isfile():
                with archive.extractfile(member) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output, length=1024*1024)
                target.chmod((member.mode & 0o755) | 0o600)
            elif member.issym():
                if os.path.isabs(member.linkname):
                    raise InvalidSubmission(f"Expected relative source link: {name}")
                within(root, target.parent / member.linkname)
                target.symlink_to(member.linkname)
                symlinks.append(target)
            elif member.islnk():
                link = PurePosixPath(member.linkname)
                if link.is_absolute() or ".." in link.parts:
                    raise InvalidSubmission(f"Expected project-relative hard link: {name}")
                hardlinks.append((target, root / link))
            else:
                raise InvalidSubmission(f"Unsupported source archive entry: {name}")
    for target, original in hardlinks:
        within(root, original)
        if original.is_symlink() or not original.is_file():
            raise InvalidSubmission(f"Missing ordinary file for hard link: {original}")
        os.link(original, target)
    for path in symlinks:
        within(root, path)
    if not found:
        raise ValueError("The source archive was empty")
    print(f"Restored {len(found)} workspace entries, including {len(symlinks)} symbolic links and {len(hardlinks)} hard links.")


if __name__ == "__main__":
    try:
        restore(sys.stdin.buffer, Path(sys.argv[1]))
    except InvalidSubmission as error:
        print(f"Invalid submitted workspace: {error}", file=sys.stderr)
        raise SystemExit(3)
