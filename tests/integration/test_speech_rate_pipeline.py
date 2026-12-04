import wave

import pytest

from dubforge.config import DubConfig
from dubforge.errors import MediaError
from dubforge.media.audio import fit_audio, RATE
from dubforge.media.runner import CommandRunner
from dubforge.providers.base import Providers
from dubforge.providers.demo import demo_providers
from dubforge.services.pipeline import DubbingPipeline
from dubforge.storage.jobs import JobStore


pytestmark = pytest.mark.media


def generate_audio(path, duration):
    CommandRunner().run(
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi",
        "-i", f"sine=frequency=440:duration={duration}",
        "-ar", "16000",
        "-c:a", "pcm_s16le",
        "-f", "wav",
        str(path),
    )


def test_audio_fits_at_rate_limit(
    sample_video, tmp_path
):
    source = tmp_path / "speech.wav"
    output = tmp_path / "fitted.wav"

    generate_audio(source, 1.5)

    fit_audio(
        source,
        output,
        1.0,
        CommandRunner(),
        max_speech_rate=1.5,
    )

    with wave.open(str(output), "rb") as audio:
        assert audio.getframerate() == RATE
        assert audio.getnframes() == RATE


def test_pipeline_rejects_excessive_speech(
    sample_video, tmp_path
):
    class LongSpeech:
        def synthesize(
            self, text, language, output
        ):
            generate_audio(output, 4.0)

    demo = demo_providers()

    providers = Providers(
        demo.transcriber,
        demo.translator,
        LongSpeech(),
    )

    output = tmp_path / "dubbed.mp4"
    store = JobStore(tmp_path / "jobs.db")

    pipeline = DubbingPipeline(
        providers,
        DubConfig(max_speech_rate=1.2),
        store,
    )

    with pytest.raises(
        MediaError, match="exceeding configured limit"
    ):
        pipeline.run(sample_video, output)

    assert not output.exists()

    assert store.recent()[0]["status"] == "failed"

    assert not list(
        tmp_path.glob("dubforge-*")
    )
