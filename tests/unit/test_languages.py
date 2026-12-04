import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dubforge.config import DubConfig
from dubforge.errors import ValidationError
from dubforge.providers.languages import (
    resolve_language,
    validate_google_languages,
)
from dubforge.providers.registry import get_providers
from dubforge.services.pipeline import DubbingPipeline


SUPPORTED = {
    "en": "English",
    "hi": "Hindi",
    "fr": "French",
    "zh-CN": "Chinese",
    "zh-TW": "Traditional Chinese",
}


@pytest.mark.parametrize(
    "language,expected",
    [
        ("en", "en"),
        ("en-US", "en"),
        ("HI-IN", "hi"),
        ("fr-FR", "fr"),
        ("zh-CN", "zh-CN"),
        ("zh-tw", "zh-TW"),
    ],
)
def test_supported_languages(language, expected):
    assert resolve_language(language, SUPPORTED) == expected


@pytest.mark.parametrize("language", ["zz", "", "123"])
def test_unsupported_languages(language):
    with pytest.raises(ValidationError):
        resolve_language(language, SUPPORTED)


@pytest.fixture
def provider_languages(monkeypatch):
    monkeypatch.setitem(
        sys.modules,
        "googletrans",
        SimpleNamespace(LANGUAGES=SUPPORTED),
    )
    monkeypatch.setitem(
        sys.modules,
        "gtts.lang",
        SimpleNamespace(
            tts_langs=lambda: {
                "en": "English",
                "hi": "Hindi",
            }
        ),
    )


def test_valid_provider_languages(provider_languages):
    validate_google_languages("en-US", "hi")


def test_target_without_tts_support(provider_languages):
    with pytest.raises(ValidationError):
        validate_google_languages("en-US", "fr")


def test_invalid_source(provider_languages):
    with pytest.raises(ValidationError):
        validate_google_languages("zz", "hi")


def test_validation_before_media_processing(
    provider_languages, monkeypatch, tmp_path
):
    probe = Mock()

    monkeypatch.setattr(
        "dubforge.services.pipeline.probe", probe
    )

    source = tmp_path / "input.mp4"
    source.touch()

    pipeline = DubbingPipeline(
        get_providers("google"),
        DubConfig(target_lang="zz"),
    )

    with pytest.raises(ValidationError):
        pipeline.run(source, tmp_path / "output.mp4")

    probe.assert_not_called()
    assert not (tmp_path / "output.mp4").exists()
