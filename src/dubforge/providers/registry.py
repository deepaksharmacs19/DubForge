from .base import Providers
from .languages import validate_google_languages
from .demo import demo_providers
from .google_asr import GoogleSpeech
from .google_translate import GoogleTranslation
from .google_tts import GoogleTTS
from ..errors import ValidationError

def get_providers(name: str) -> Providers:
    if name == "demo":
        return demo_providers()
    if name == "google":
        return Providers(GoogleSpeech(), GoogleTranslation(), GoogleTTS(),
                         validate_languages=validate_google_languages)
    raise ValidationError(f"Unknown provider bundle: {name}")
