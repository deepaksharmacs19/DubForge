import math
import wave

from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from ..errors import MediaError, ValidationError
from ..evals.metrics import (
    normalize,
    word_error_rate,
    character_error_rate,
)
from ..media.runner import CommandRunner
from ..media.timing import stream_durations
from ..providers.base import Transcriber


def transcribe_video(
    video: Path,
    transcriber: Transcriber,
    language: str,
    runner: CommandRunner,
) -> str:
    """Extract a short audio clip for ASR evaluation."""

    with TemporaryDirectory(
        prefix="dubforge-audio-eval-"
    ) as directory:

        audio = Path(directory) / "evaluation.wav"

        runner.run(
            "ffmpeg",
            "-nostdin",
            "-v", "error",
            "-y",
            "-i", str(video.resolve()),
            "-map", "0:a:0",
            "-vn",
            "-t", "31",
            "-ac", "1",
            "-ar", "16000",
            "-c:a", "pcm_s16le",
            str(audio),
        )

        with wave.open(str(audio), "rb") as handle:
            duration = (
                handle.getnframes()
                / handle.getframerate()
            )

        if not 0 < duration <= 30:
            raise ValidationError(
                "ASR evaluation requires a clip "
                "of at most 30 seconds"
            )

        return transcriber.transcribe(
            audio, language
        )


def evaluate_audio(
    video: Path,
    reference: str,
    *,
    hypothesis: str | None = None,
    transcriber: Transcriber | None = None,
    language: str = "en-US",
    max_wer: float = 0.20,
    max_cer: float = 0.15,
    max_drift_ms: float = 80.0,
    runner: CommandRunner | None = None,
) -> dict:
    """Evaluate transcript accuracy and stream duration drift."""

    if not isinstance(reference, str) or not normalize(reference):
        raise ValidationError(
            "Reference transcript must contain text"
        )

    if (hypothesis is None) == (transcriber is None):
        raise ValidationError(
            "Provide exactly one hypothesis or transcriber"
        )

    thresholds = {
        "wer": max_wer,
        "cer": max_cer,
        "duration_drift_ms": max_drift_ms,
    }

    for name, value in thresholds.items():
        if not math.isfinite(value) or value < 0:
            raise ValidationError(
                f"Invalid threshold: {name}"
            )

    if not video.is_file():
        raise ValidationError(
            "Evaluation video does not exist"
        )

    runner = runner or CommandRunner()

    audio_duration, video_duration = stream_durations(
        video, runner
    )

    if transcriber is not None:
        if audio_duration > Decimal("30"):
            raise ValidationError(
                "ASR evaluation requires a clip "
                "of at most 30 seconds"
            )

        hypothesis = transcribe_video(
            video, transcriber, language, runner
        )

        transcript_source = "asr"

    else:
        transcript_source = "external_transcript"

    if not isinstance(hypothesis, str):
        raise ValidationError(
            "Hypothesis must be a string"
        )

    wer = word_error_rate(reference, hypothesis)

    cer = character_error_rate(
        reference, hypothesis
    )

    drift = abs(
        audio_duration - video_duration
    ) * Decimal("1000")

    if not math.isfinite(float(drift)):
        raise MediaError("Invalid duration drift")

    checks = {
        "wer": wer <= max_wer,
        "cer": cer <= max_cer,
        "duration_drift": (
            drift <= Decimal(str(max_drift_ms))
        ),
    }

    return {
        "video": str(video),
        "transcript_source": transcript_source,
        "audio_duration_seconds": float(audio_duration),
        "video_duration_seconds": float(video_duration),
        "duration_drift_ms": float(drift),
        "wer": wer,
        "cer": cer,
        "thresholds": thresholds,
        "checks": checks,
        "passed": all(checks.values()),
    }
