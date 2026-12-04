import asyncio
from ..errors import ProviderError
from .retries import retry_call

class GoogleTranslation:
    def translate(self, text: str, source: str, target: str) -> str:
        async def request():
            from googletrans import Translator
            async with Translator(raise_exception=True) as client:
                result = await asyncio.wait_for(client.translate(text, src=source.split("-")[0].lower(), dest=target.lower()), 30)
                return result.text
        try:
            return retry_call(
                lambda: asyncio.run(request()),
                googletrans=True,
            )
        except ImportError as exc:
            raise ProviderError("Install dubforge-toolkit[online]") from exc
        except Exception as exc:
            raise ProviderError("Translation failed") from exc
