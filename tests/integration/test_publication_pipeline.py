import errno
from unittest.mock import Mock

import pytest

from dubforge.config import DubConfig
from dubforge.media.probe import probe
from dubforge.media.runner import CommandRunner
from dubforge.providers.demo import demo_providers
from dubforge.services.pipeline import DubbingPipeline
from dubforge.storage.jobs import JobStore


pytestmark = pytest.mark.media


def test_pipeline_without_hard_links(
    sample_video, tmp_path, monkeypatch
):
    output = tmp_path / "dubbed.mp4"
    store = JobStore(tmp_path / "jobs.db")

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

    result = DubbingPipeline(
        demo_providers(),
        DubConfig(),
        store,
    ).run(sample_video, output)

    assert result.output == output
    assert output.is_file()

    runner = CommandRunner()

    original = probe(sample_video, runner)
    published = probe(output, runner)

    assert published.has_video
    assert published.has_audio

    assert published.duration == pytest.approx(
        original.duration,
        abs=0.08,
    )

    assert store.recent()[0]["status"] == "succeeded"

    assert not list(
        tmp_path.glob("dubforge-*")
    )

    link.assert_called_once()
