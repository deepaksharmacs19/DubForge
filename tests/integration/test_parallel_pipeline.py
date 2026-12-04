from threading import Barrier, Lock

import pytest

from dubforge.cli import main
from dubforge.config import DubConfig
from dubforge.errors import ProviderError
from dubforge.media.probe import probe
from dubforge.media.runner import CommandRunner
from dubforge.providers.base import Providers
from dubforge.providers.demo import demo_providers
from dubforge.services.pipeline import DubbingPipeline
from dubforge.storage.jobs import JobStore


pytestmark = pytest.mark.media


def test_parallel_pipeline(
    sample_video, tmp_path
):
    output = tmp_path / "parallel.mp4"

    store = JobStore(
        tmp_path / "jobs.db"
    )

    created = []
    lock = Lock()
    barrier = Barrier(2)

    def factory():
        providers = demo_providers()

        with lock:
            created.append(providers)

        barrier.wait(timeout=15)

        return providers

    pipeline = DubbingPipeline(
        demo_providers(),
        DubConfig(
            segment_seconds=1,
            workers=2,
        ),
        store,
        provider_factory=factory,
    )

    result = pipeline.run(
        sample_video, output
    )

    assert output.is_file()

    assert [
        caption.segment.index
        for caption in result.captions
    ] == [0, 1, 2]

    assert len(created) == 2

    assert (
        created[0].transcriber
        is not created[1].transcriber
    )

    runner = CommandRunner()

    before = probe(sample_video, runner)
    after = probe(output, runner)

    assert after.has_audio
    assert after.has_video

    assert after.duration == pytest.approx(
        before.duration, abs=0.08
    )

    assert store.recent()[0]["status"] == "succeeded"

    assert not list(
        tmp_path.glob("dubforge-*")
    )


def test_parallel_failure_cleanup(
    sample_video, tmp_path
):
    class BrokenTranslator:
        def translate(self, *args):
            raise ProviderError(
                "Parallel translation failure"
            )

    def factory():
        base = demo_providers()

        return Providers(
            base.transcriber,
            BrokenTranslator(),
            base.synthesizer,
        )

    output = tmp_path / "failed.mp4"
    store = JobStore(tmp_path / "jobs.db")

    pipeline = DubbingPipeline(
        demo_providers(),
        DubConfig(
            segment_seconds=1,
            workers=2,
        ),
        store,
        provider_factory=factory,
    )

    with pytest.raises(
        ProviderError,
        match="Parallel translation failure",
    ):
        pipeline.run(sample_video, output)

    assert not output.exists()

    assert store.recent()[0]["status"] == "failed"

    assert not list(
        tmp_path.glob("dubforge-*")
    )


def test_parallel_cli(
    sample_video, tmp_path
):
    output = tmp_path / "cli-output.mp4"
    subtitles = tmp_path / "cli-output.srt"

    assert main([
        "dub", str(sample_video), "hi",
        "--provider", "demo",
        "--segment-seconds", "1",
        "--workers", "2",
        "--output", str(output),
        "--subtitles", str(subtitles),
    ]) == 0

    assert output.is_file()
    assert subtitles.is_file()
    assert subtitles.read_text(
        encoding="utf-8"
    ).count(" --> ") == 3
