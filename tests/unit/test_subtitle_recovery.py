import json
from unittest.mock import Mock

import pytest

from dubforge.cli import main
from dubforge.models import Caption, Segment, DubResult
from dubforge.services.subtitle_export import (
    publish_srt,
    retry_subtitles,
)


CONTENT = "1\n00:00:00,000 --> 00:00:01,000\nHello\n"


def test_publish_new_subtitles(tmp_path):
    output = tmp_path / "output.srt"

    publish_srt(CONTENT, output)

    assert output.read_text(
        encoding="utf-8"
    ) == CONTENT

    assert list(tmp_path.iterdir()) == [output]


def test_existing_subtitles_preserved(tmp_path):
    output = tmp_path / "output.srt"
    output.write_text("original")

    with pytest.raises(FileExistsError):
        publish_srt(CONTENT, output)

    assert output.read_text() == "original"
    assert list(tmp_path.iterdir()) == [output]


def test_explicit_overwrite(tmp_path):
    output = tmp_path / "output.srt"
    output.write_text("original")

    publish_srt(
        CONTENT, output, overwrite=True
    )

    assert output.read_text() == CONTENT


@pytest.mark.parametrize(
    "operation,overwrite",
    [
        ("link", False),
        ("replace", True),
    ],
)
def test_failed_publication_cleanup(
    tmp_path, monkeypatch, operation, overwrite
):
    output = tmp_path / "output.srt"
    output.write_text("original")

    failure = Mock(
        side_effect=PermissionError("Access denied")
    )

    monkeypatch.setattr(
        f"dubforge.services.subtitle_export.os.{operation}",
        failure,
    )

    with pytest.raises(PermissionError):
        publish_srt(
            CONTENT,
            output,
            overwrite=overwrite,
        )

    assert output.read_text() == "original"
    assert list(tmp_path.iterdir()) == [output]


@pytest.fixture
def fake_pipeline(monkeypatch, tmp_path):
    output = tmp_path / "video.mp4"

    captions = (
        Caption(
            Segment(0, 0.0, 1.0),
            "Hello",
            "Namaste",
        ),
    )

    result = DubResult(
        output=output,
        duration=1.0,
        captions=captions,
    )

    def run(*args):
        output.write_bytes(b"completed video")
        return result

    pipeline = Mock()
    pipeline.return_value.run.side_effect = run

    monkeypatch.setattr(
        "dubforge.cli.DubbingPipeline",
        pipeline,
    )

    return pipeline, output


def dub_command(tmp_path, output, subtitles):
    return [
        "dub", str(tmp_path / "input.mp4"), "hi",
        "--provider", "demo",
        "--output", str(output),
        "--subtitles", str(subtitles),
    ]


def test_successful_subtitle_export(
    fake_pipeline, tmp_path, capsys
):
    pipeline, video = fake_pipeline
    subtitles = tmp_path / "video.srt"

    assert main(
        dub_command(tmp_path, video, subtitles)
    ) == 0

    report = json.loads(
        capsys.readouterr().out
    )

    assert report["video_status"] == "succeeded"
    assert report["subtitle_status"] == "succeeded"

    assert "Namaste" in subtitles.read_text()
    assert video.is_file()

    assert not list(
        tmp_path.glob("dubforge-recovery-*")
    )


def test_failed_export_and_retry(
    fake_pipeline, tmp_path, monkeypatch, capsys
):
    pipeline, video = fake_pipeline
    subtitles = tmp_path / "video.srt"

    with monkeypatch.context() as patch:
        patch.setattr(
            "dubforge.cli.publish_srt",
            Mock(side_effect=PermissionError(
                "Access denied"
            )),
        )

        assert main(
            dub_command(tmp_path, video, subtitles)
        ) == 1

    report = json.loads(
        capsys.readouterr().out
    )

    assert report["video_status"] == "succeeded"
    assert report["subtitle_status"] == "failed"

    from pathlib import Path

    recovery = Path(report["recovery_srt"])

    assert recovery.is_file()
    assert not subtitles.exists()

    assert video.read_bytes() == b"completed video"

    assert main([
        "retry-subtitles",
        str(recovery),
        "--output", str(subtitles),
    ]) == 0

    assert "Namaste" in subtitles.read_text()
    assert video.read_bytes() == b"completed video"

    pipeline.return_value.run.assert_called_once()


def test_recovery_creation_failure(
    fake_pipeline, tmp_path, monkeypatch, capsys
):
    _, video = fake_pipeline
    subtitles = tmp_path / "video.srt"

    monkeypatch.setattr(
        "dubforge.cli.save_recovery_srt",
        Mock(side_effect=PermissionError(
            "Cannot save recovery"
        )),
    )

    assert main(
        dub_command(tmp_path, video, subtitles)
    ) == 1

    report = json.loads(
        capsys.readouterr().out
    )

    assert report["video_status"] == "succeeded"
    assert report["subtitle_status"] == "failed"
    assert report["recovery_srt"] is None

    assert video.read_bytes() == b"completed video"


def test_retry_preserves_existing_destination(tmp_path):
    recovery = tmp_path / "recovery.srt"
    destination = tmp_path / "output.srt"

    recovery.write_text(CONTENT)
    destination.write_text("original")

    with pytest.raises(FileExistsError):
        retry_subtitles(
            recovery, destination
        )

    assert recovery.read_text() == CONTENT
    assert destination.read_text() == "original"


def test_retry_rejects_same_path(tmp_path):
    recovery = tmp_path / "recovery.srt"
    recovery.write_text(CONTENT)

    with pytest.raises(
        ValueError, match="must differ"
    ):
        retry_subtitles(
            recovery, recovery
        )

    assert recovery.read_text() == CONTENT


def test_missing_recovery_file(tmp_path):
    recovery = tmp_path / "missing.srt"
    destination = tmp_path / "output.srt"

    assert main([
        "retry-subtitles",
        str(recovery),
        "--output", str(destination),
    ]) == 1

    assert not destination.exists()
