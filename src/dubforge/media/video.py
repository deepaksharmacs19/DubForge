import math
from pathlib import Path

from ..errors import ValidationError
from .runner import CommandRunner


def mux_video(
    source: Path,
    audio: Path,
    output: Path,
    duration: float,
    runner: CommandRunner,
    background_volume: float = 0.0,
):
    if (
        not math.isfinite(background_volume)
        or not 0 <= background_volume <= 1
    ):
        raise ValidationError(
            "background_volume must be between 0 and 1"
        )

    command = [
        "-nostdin", "-v", "error", "-y",
        "-i", str(source.resolve()),
        "-i", str(audio.resolve()),
    ]

    if background_volume > 0:
        filters = (
            "[1:a:0]aformat=sample_rates=24000:"
            "channel_layouts=stereo,apad[dub];"
            "[0:a:0]aformat=sample_rates=24000:"
            "channel_layouts=stereo,apad[original];"
            "[dub][original]amix=inputs=2:"
            "duration=first:dropout_transition=0:"
            f"weights=1 {background_volume}:"
            "normalize=1[mixed]"
        )

        command += [
            "-filter_complex", filters,
            "-map", "0:v:0",
            "-map", "[mixed]",
        ]

    else:
        command += [
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-af", "apad",
        ]

    command += [
        "-map_metadata", "-1",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:a", "aac",
        "-t", str(duration),
        "-movflags", "+faststart",
        str(output.resolve()),
    ]

    runner.run("ffmpeg", *command)
