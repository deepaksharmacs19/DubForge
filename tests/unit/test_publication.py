import errno
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest

from dubforge.services.publication import (
    publish_output,
    unsupported_hard_link,
)


@pytest.fixture
def source(tmp_path):
    file = tmp_path / "rendered.mp4"
    file.write_bytes(b"completed video content")
    return file


@pytest.fixture
def unsupported_link(monkeypatch):
    link = Mock(
        side_effect=OSError(
            errno.ENOTSUP,
            "Hard links unsupported",
        )
    )

    monkeypatch.setattr(
        "dubforge.services.publication.os.link",
        link,
    )

    return link


def test_regular_publication(source, tmp_path):
    output = tmp_path / "output.mp4"

    publish_output(source, output)

    assert output.read_bytes() == source.read_bytes()


def test_explicit_overwrite(source, tmp_path):
    output = tmp_path / "output.mp4"
    output.write_bytes(b"old video")

    expected = source.read_bytes()

    publish_output(
        source,
        output,
        overwrite=True,
    )

    assert output.read_bytes() == expected
    assert not source.exists()


def test_existing_output_preserved(source, tmp_path):
    output = tmp_path / "output.mp4"
    output.write_bytes(b"original video")

    with pytest.raises(FileExistsError):
        publish_output(source, output)

    assert output.read_bytes() == b"original video"
    assert source.exists()


@pytest.mark.parametrize(
    "code",
    [
        errno.ENOTSUP,
        errno.ENOSYS,
        errno.EXDEV,
        errno.EPERM,
    ],
)
def test_unsupported_filesystem_fallback(
    source, tmp_path, monkeypatch, code
):
    output = tmp_path / "output.mp4"

    link = Mock(
        side_effect=OSError(code, "Unsupported")
    )

    monkeypatch.setattr(
        "dubforge.services.publication.os.link",
        link,
    )

    publish_output(source, output)

    assert output.read_bytes() == source.read_bytes()
    link.assert_called_once()


@pytest.mark.parametrize("code", [1, 50])
def test_windows_error_classification(code):
    error = OSError("Unsupported Windows operation")
    error.winerror = code

    assert unsupported_hard_link(error)


@pytest.mark.parametrize(
    "code",
    [
        errno.EACCES,
        errno.ENOSPC,
        errno.ENOENT,
    ],
)
def test_unrelated_errors_not_hidden(
    source, tmp_path, monkeypatch, code
):
    output = tmp_path / "output.mp4"

    monkeypatch.setattr(
        "dubforge.services.publication.os.link",
        Mock(side_effect=OSError(code, "Failure")),
    )

    copy = Mock()

    monkeypatch.setattr(
        "dubforge.services.publication.exclusive_copy",
        copy,
    )

    with pytest.raises(OSError) as caught:
        publish_output(source, output)

    assert caught.value.errno == code
    assert not output.exists()

    copy.assert_not_called()


def test_fallback_preserves_existing_output(
    source, tmp_path, unsupported_link
):
    output = tmp_path / "output.mp4"
    output.write_bytes(b"original video")

    with pytest.raises(FileExistsError):
        publish_output(source, output)

    assert output.read_bytes() == b"original video"


def test_failed_copy_removes_partial_file(
    source, tmp_path, monkeypatch, unsupported_link
):
    output = tmp_path / "output.mp4"

    def interrupted(original, destination, length):
        destination.write(b"partial video")
        raise OSError(
            errno.ENOSPC,
            "Storage full",
        )

    monkeypatch.setattr(
        "dubforge.services.publication.shutil.copyfileobj",
        interrupted,
    )

    with pytest.raises(OSError):
        publish_output(source, output)

    assert not output.exists()
    assert source.exists()


def test_concurrent_publication(
    tmp_path, unsupported_link
):
    first = tmp_path / "first.mp4"
    second = tmp_path / "second.mp4"
    output = tmp_path / "output.mp4"

    first.write_bytes(b"A" * 100000)
    second.write_bytes(b"B" * 100000)

    barrier = Barrier(2)

    def worker(source):
        barrier.wait(timeout=10)

        try:
            publish_output(source, output)
            return True

        except FileExistsError:
            return False

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:
        a = executor.submit(worker, first)
        b = executor.submit(worker, second)

        outcomes = [
            a.result(timeout=20),
            b.result(timeout=20),
        ]

    assert sorted(outcomes) == [False, True]

    assert output.read_bytes() in (
        first.read_bytes(),
        second.read_bytes(),
    )


def test_missing_source_does_not_create_output(
    tmp_path, unsupported_link
):
    source = tmp_path / "missing.mp4"
    output = tmp_path / "output.mp4"

    with pytest.raises(FileNotFoundError):
        publish_output(source, output)

    assert not output.exists()
