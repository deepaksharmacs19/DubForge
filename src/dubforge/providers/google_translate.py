import asyncio
from ..errors import ProviderError, ValidationError
from .languages import resolve_language

class GoogleTranslation:
    def translate(self, text: str, source: str, target: str) -> str:
        async def request():
            from googletrans import Translator, LANGUAGES
            async with Translator(raise_exception=True) as client:
                result = await asyncio.wait_for(client.translate(text, src=resolve_language(source, LANGUAGES), dest=resolve_language(target, LANGUAGES)), 30)
                return result.text
        try:
            return asyncio.run(request())
        except ValidationError:
            raise
        except ImportError as exc:
            raise ProviderError("Install dubforge-toolkit[online]") from exc
        except Exception as exc:
            raise ProviderError("Translation failed") from exc
