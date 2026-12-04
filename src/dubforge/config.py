from dataclasses import dataclass
from pathlib import Path
import math
import re
from .errors import ValidationError

@dataclass(frozen=True)
class DubConfig:
    source_lang: str = "en-US"
    target_lang: str = "hi"
    segment_seconds: float = 25.0
    media_timeout: float = 300.0
    overwrite: bool = False
    max_speech_rate: float | None = None

    def validate(self):
        validate_max_speech_rate(self.max_speech_rate)
        for lang in (self.source_lang, self.target_lang):
            if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*", lang):
                raise ValidationError(f"Invalid language tag: {lang}")
        if not math.isfinite(self.segment_seconds) or not 1 <= self.segment_seconds <= 60:
            raise ValidationError("segment_seconds must be between 1 and 60")
        if not math.isfinite(self.media_timeout) or self.media_timeout <= 0:
            raise ValidationError("media_timeout must be positive and finite")

def validate_max_speech_rate(value: float | None):
    if value is not None and (
        not math.isfinite(value) or value < 1.0
    ):
        raise ValidationError(
            "max_speech_rate must be finite and at least 1.0"
        )


def validate_paths(source: Path, output: Path, overwrite: bool = False):
    if not source.is_file() or source.suffix.lower() not in {".mp4", ".avi", ".mov", ".mkv", ".webm"}:
        raise ValidationError("Input must be an existing supported video file")
    if output.suffix.lower() != ".mp4":
        raise ValidationError("Output must use .mp4")
    if source.resolve() == output.resolve():
        raise ValidationError("Input and output must differ")
    if output.exists() and not overwrite:
        raise ValidationError("Output exists; use --overwrite explicitly")
    if not output.parent.is_dir():
        raise ValidationError("Output parent directory does not exist")
