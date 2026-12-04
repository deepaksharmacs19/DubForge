from pathlib import Path
from ..errors import ProviderError
from .retries import retry_call

class GoogleSpeech:
    def transcribe(self, audio: Path, language: str) -> str:
        try:
            import speech_recognition as sr
            recognizer = sr.Recognizer()
            recognizer.operation_timeout = 30
            with sr.AudioFile(str(audio)) as source:
                recording = recognizer.record(source)
            try:
                return retry_call(lambda: recognizer.recognize_google(
                    recording, language=language
                ))
            except sr.UnknownValueError:
                return ""  # silence or unintelligible speech
        except ImportError as exc:
            raise ProviderError("Install dubforge-toolkit[online]") from exc
        except Exception as exc:
            raise ProviderError("Speech recognition failed") from exc
