from collections.abc import Mapping

from ..errors import ValidationError


def resolve_language(
    language: str,
    supported: Mapping[str, str],
) -> str:
    """Resolve a language against provider capabilities."""

    normalized = language.strip().lower()

    available = {
        code.lower(): code for code in supported
    }

    if normalized in available:
        return available[normalized]

    primary = normalized.split("-")[0]

    if primary in available:
        return available[primary]

    raise ValidationError(
        f"Unsupported language: {language}"
    )


def validate_google_languages(
    source: str,
    target: str,
) -> None:
    try:
        from googletrans import LANGUAGES
        from gtts.lang import tts_langs
    except ImportError as exc:
        raise ValidationError(
            "Install dubforge-toolkit[online]"
        ) from exc

    resolve_language(source, LANGUAGES)
    resolve_language(target, LANGUAGES)
    resolve_language(target, tts_langs())
