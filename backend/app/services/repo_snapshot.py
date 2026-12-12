"""Download one commit of a repository as a tarball and unpack it safely into a temp folder.

A tarball is untrusted input: it can hold "../" paths, absolute paths, links pointing
outside the folder, or gigabytes of data. We defend at every step:
- the download stops at a size limit (50 MB by default)
- tarfile's "data" filter refuses unsafe paths, links that escape, devices and odd modes
- links are skipped entirely: we read files, we never follow anything
- the unpacked total and the file count are capped; single files over the limit are skipped
- nothing from the repo is ever imported or run, and the folder is deleted afterwards
"""

import logging
import tarfile
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from app.services.github_api import GitHubApi

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SnapshotLimits:
    max_download_bytes: int = 50_000_000  # compressed tarball
    max_total_bytes: int = 200_000_000  # everything we unpack
    max_files: int = 20_000
    max_file_bytes: int = 1_000_000  # bigger files are skipped, not unpacked


@dataclass
class Snapshot:
    root: Path  # the repo's top folder: root / "app" / "payment.py"
    file_count: int = 0
    skipped: list[str] = field(default_factory=list)  # "/" paths left out as too large


class SnapshotError(Exception):
    """The tarball is too big or unsafe. The analysis fails with this message."""


def download_tarball(
    github: GitHubApi, full_name: str, sha: str, dest: BinaryIO, limits: SnapshotLimits
) -> int:
    """Stream the tarball of one commit into `dest`. Returns the number of bytes."""
    size = 0
    with github.stream(f"/repos/{full_name}/tarball/{sha}") as response:
        for chunk in response.iter_bytes():
            size += len(chunk)
            if size > limits.max_download_bytes:
                raise SnapshotError(
                    f"The repository download is over {limits.max_download_bytes // 1_000_000} MB"
                )
            dest.write(chunk)
    return size


def extract_tarball(tar_path: Path, dest: Path, limits: SnapshotLimits) -> Snapshot:
    """Unpack into dest, dropping GitHub's top folder ("owner-repo-sha/")."""
    dest.mkdir(parents=True, exist_ok=True)
    snapshot = Snapshot(root=dest)
    try:
        with tarfile.open(tar_path, mode="r:*") as tar:
            _extract_members(tar, dest, limits, snapshot)
    except tarfile.FilterError as exc:
        # filter="data" refused a member: an absolute path, "../", or a link escaping dest.
        raise SnapshotError(f"Unsafe path in the repository archive: {exc}") from exc
    except (tarfile.ReadError, EOFError) as exc:
        raise SnapshotError("The repository archive is damaged") from exc
    return snapshot


def _extract_members(
    tar: tarfile.TarFile, dest: Path, limits: SnapshotLimits, snapshot: Snapshot
) -> None:
    total = 0
    for member in tar:
        parts = member.name.split("/", 1)
        if len(parts) < 2 or not parts[1]:
            continue  # the top folder itself, or GitHub's pax header
        if not (member.isfile() or member.isdir()):
            continue  # symlinks, hard links, devices: skipped, never followed
        if member.isfile():
            if member.size > limits.max_file_bytes:
                snapshot.skipped.append(parts[1])
                continue
            total += member.size
            snapshot.file_count += 1
            if total > limits.max_total_bytes:
                raise SnapshotError("The repository is too large to analyze")
            if snapshot.file_count > limits.max_files:
                raise SnapshotError(f"The repository has over {limits.max_files} files")
        # filter="data" (Python 3.12+, and 3.11.4+) refuses absolute paths, "../",
        # and anything that would land outside dest.
        tar.extract(member.replace(name=parts[1], deep=False), dest, filter="data")


@contextmanager
def repo_snapshot(
    github: GitHubApi, full_name: str, sha: str, limits: SnapshotLimits | None = None
) -> Iterator[Snapshot]:
    """Usage:

        with repo_snapshot(github, "octo/demo", sha) as snap:
            parse_repo_file(snap.root, "app/payment.py")

    The temp folder is deleted when the block ends, even after an error.
    """
    limits = limits or SnapshotLimits()
    # ignore_cleanup_errors: on Windows a virus scanner can briefly lock a file.
    with tempfile.TemporaryDirectory(prefix="mergelens-", ignore_cleanup_errors=True) as tmp:
        tmp_path = Path(tmp)
        tar_path = tmp_path / "repo.tar.gz"
        with tar_path.open("wb") as file:
            size = download_tarball(github, full_name, sha, file, limits)
        snapshot = extract_tarball(tar_path, tmp_path / "repo", limits)
        tar_path.unlink()  # free the disk space before the analysis starts
        logger.info(
            "Snapshot of %s@%s: %d bytes, %d files, %d skipped",
            full_name,
            sha[:7],
            size,
            snapshot.file_count,
            len(snapshot.skipped),
        )
        yield snapshot
