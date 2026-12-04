from pathlib import Path

from ..errors import ProviderError


class WhisperSpeech:
    """Local CPU-based speech recognition using faster-whisper."""

    def __init__(self, model_path: Path):
        self.model_path = Path(model_path).resolve()
        self._model = None

        required = (
            "model.bin",
            "config.json",
            "tokenizer.json",
        )

        if not self.model_path.is_dir():
            raise ProviderError(
                "Whisper model directory does not exist"
            )

        for filename in required:
            if not (self.model_path / filename).is_file():
                raise ProviderError(
                    f"Whisper model file missing: {filename}"
                )

    def _load_model(self):
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise ProviderError(
                    "Install dubforge-toolkit[whisper]"
                ) from exc

            self._model = WhisperModel(
                str(self.model_path),
                device="cpu",
                compute_type="int8",
                local_files_only=True,
            )

        return self._model

    def transcribe(
        self, audio: Path, language: str
    ) -> str:
        try:
            model = self._load_model()

            normalized = language.split("-")[0].lower()

            segments, _ = model.transcribe(
                str(audio),
                language=normalized,
                task="transcribe",
                beam_size=5,
                condition_on_previous_text=False,
            )

            return " ".join(
                segment.text.strip()
                for segment in segments
                if segment.text.strip()
            )

        except ProviderError:
            raise

        except Exception as exc:
            raise ProviderError(
                "Local Whisper transcription failed"
            ) from exc
