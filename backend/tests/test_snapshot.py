"""Downloading and unpacking a repo tarball: the happy path and every unsafe archive."""

import io
import tarfile
from pathlib import Path

import pytest

from app.services.github_api import GitHubApi
from app.services.repo_snapshot import (
    SnapshotError,
    SnapshotLimits,
    extract_tarball,
    repo_snapshot,
)
from tests.fake_github import FakeGitHub
from tests.helpers import TEST_SETTINGS

TOP = "octo-mansi-mergelens-demo-abc1234"  # GitHub's top folder inside every tarball
SHA = "abc1234" + "0" * 33


def make_tarball(files: dict[str, bytes], links: dict[str, str] | None = None) -> bytes:
    """A .tar.gz in memory. `links` maps a link's name to where it points."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        top = tarfile.TarInfo(TOP)
        top.type = tarfile.DIRTYPE
        tar.addfile(top)
        for name, content in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
        for name, target in (links or {}).items():
            info = tarfile.TarInfo(name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)
    return buffer.getvalue()


def write(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "repo.tar.gz"
    path.write_bytes(data)
    return path


def github_api(fake: FakeGitHub) -> GitHubApi:
    return GitHubApi(TEST_SETTINGS, fake.client(), token_provider=lambda: "ghu_test")


def test_snapshot_downloads_unpacks_and_cleans_up() -> None:
    fake = FakeGitHub()
    fake.tarball = make_tarball(
        {f"{TOP}/app/payment.py": b"def charge():\n    pass\n", f"{TOP}/README.md": b"hi"}
    )

    with repo_snapshot(github_api(fake), "octo-mansi/mergelens-demo", SHA) as snap:
        root = snap.root
        assert (root / "app" / "payment.py").read_bytes().startswith(b"def charge")
        assert snap.file_count == 2

    assert not root.exists()  # the temp folder is gone afterwards
    codeload = [r for r in fake.requests if r.url.host == "codeload.github.com"]
    assert len(codeload) == 1
    # Our GitHub token must not travel to the redirect's host.
    assert "authorization" not in codeload[0].headers


def test_folder_is_deleted_even_when_analysis_fails() -> None:
    fake = FakeGitHub()
    fake.tarball = make_tarball({f"{TOP}/a.py": b"x = 1\n"})

    with pytest.raises(RuntimeError):
        with repo_snapshot(github_api(fake), "octo-mansi/mergelens-demo", SHA) as snap:
            root = snap.root
            raise RuntimeError("the parser crashed")

    assert not root.exists()


def test_download_stops_at_the_size_limit() -> None:
    fake = FakeGitHub()
    fake.tarball = b"x" * 5_000

    with pytest.raises(SnapshotError, match="over"):
        with repo_snapshot(
            github_api(fake),
            "octo-mansi/mergelens-demo",
            SHA,
            SnapshotLimits(max_download_bytes=1_000),
        ):
            pass


def test_path_traversal_is_refused(tmp_path: Path) -> None:
    tar = write(tmp_path, make_tarball({f"{TOP}/../../evil.py": b"boom"}))

    with pytest.raises(SnapshotError, match="Unsafe"):
        extract_tarball(tar, tmp_path / "out", SnapshotLimits())
    assert not (tmp_path / "evil.py").exists()


def test_links_are_skipped_not_followed(tmp_path: Path) -> None:
    tar = write(
        tmp_path,
        make_tarball({f"{TOP}/ok.py": b"x = 1\n"}, links={f"{TOP}/passwd.py": "/etc/passwd"}),
    )

    snap = extract_tarball(tar, tmp_path / "out", SnapshotLimits())

    assert (snap.root / "ok.py").exists()
    assert not (snap.root / "passwd.py").exists()


def test_big_files_are_skipped_and_reported(tmp_path: Path) -> None:
    tar = write(
        tmp_path,
        make_tarball({f"{TOP}/small.py": b"x = 1\n", f"{TOP}/data/huge.json": b"0" * 2_000}),
    )

    snap = extract_tarball(tar, tmp_path / "out", SnapshotLimits(max_file_bytes=1_000))

    assert snap.skipped == ["data/huge.json"]
    assert not (snap.root / "data" / "huge.json").exists()


def test_total_size_and_file_count_are_capped(tmp_path: Path) -> None:
    files = {f"{TOP}/f{i}.py": b"x = 1\n" for i in range(10)}
    tar = write(tmp_path, make_tarball(files))

    with pytest.raises(SnapshotError, match="files"):
        extract_tarball(tar, tmp_path / "a", SnapshotLimits(max_files=5))
    with pytest.raises(SnapshotError, match="too large"):
        extract_tarball(tar, tmp_path / "b", SnapshotLimits(max_total_bytes=30))


def test_damaged_archive_is_a_clear_error(tmp_path: Path) -> None:
    tar = write(tmp_path, b"this is not a tarball")

    with pytest.raises(SnapshotError, match="damaged"):
        extract_tarball(tar, tmp_path / "out", SnapshotLimits())
