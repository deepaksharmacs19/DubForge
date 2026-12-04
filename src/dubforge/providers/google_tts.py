from pathlib import Path
from ..errors import ProviderError, ValidationError
from .languages import resolve_language

class GoogleTTS:
    def synthesize(self, text: str, language: str, output: Path) -> None:
        try:
            from gtts import gTTS
            from gtts.lang import tts_langs
            gTTS(text=text, lang=resolve_language(language, tts_langs()), timeout=30).save(str(output))
        except ValidationError:
            raise
        except ImportError as exc:
            raise ProviderError("Install dubforge-toolkit[online]") from exc
        except Exception as exc:
            raise ProviderError("Speech synthesis failed") from exc
