from pathlib import Path
from tempfile import TemporaryDirectory
from ..errors import ProviderError
from .retries import retry_call

class GoogleTTS:
    def synthesize(self, text: str, language: str, output: Path) -> None:
        try:
            from gtts import gTTS
            with TemporaryDirectory(
                prefix="dubforge-tts-", dir=output.parent
            ) as work:
                temporary = Path(work) / "speech.mp3"

                retry_call(
                    lambda: gTTS(
                        text=text,
                        lang=language.split("-")[0].lower(),
                        timeout=30,
                    ).save(str(temporary))
                )

                temporary.replace(output)
        except ImportError as exc:
            raise ProviderError("Install dubforge-toolkit[online]") from exc
        except Exception as exc:
            raise ProviderError("Speech synthesis failed") from exc
