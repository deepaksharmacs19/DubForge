import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dubforge.cli import main
from dubforge.evals.dataset import load_cases
from dubforge.harness.runner import evaluate
from dubforge.providers.registry import get_providers


def translation_case(**updates):
    case = {
        "id": "translation-1",
        "kind": "translation",
        "source": "en",
        "target": "es",
        "text": "Hello",
        "expected": "Hola",
    }

    case.update(updates)
    return case


def save_dataset(tmp_path, cases):
    path = tmp_path / "dataset.json"
    path.write_text(
        json.dumps(cases),
        encoding="utf-8",
    )
    return path


def mock_providers(response):
    return SimpleNamespace(
        translator=SimpleNamespace(
            translate=Mock(return_value=response)
        ),
        transcriber=SimpleNamespace(
            transcribe=Mock(return_value=response)
        ),
    )


def test_default_smoke_compatibility():
    report = evaluate(
        load_cases(),
        get_providers("demo"),
    )

    assert report["total"] == 3
    assert report["passed"] == 3
    assert report["errors"] == 0


def test_load_alternative_references(tmp_path):
    case = translation_case(
        alternatives=["Buenas", "Saludos"]
    )

    path = save_dataset(tmp_path, [case])

    assert load_cases(path)[0] == case


@pytest.mark.parametrize(
    "alternatives",
    [
        None,
        "Hola",
        {},
        [123],
        [""],
        ["   "],
    ],
)
def test_invalid_alternatives(tmp_path, alternatives):
    path = save_dataset(
        tmp_path,
        [translation_case(alternatives=alternatives)],
    )

    with pytest.raises(ValueError):
        load_cases(path)


def test_alternative_translation_accepted():
    report = evaluate(
        [
            translation_case(
                alternatives=["Buenas"]
            )
        ],
        mock_providers("Buenas!"),
    )

    assert report["passed"] == 1
    assert report["exact_match_rate"] == 1.0


def test_best_reference_wer():
    cases = [{
        "id": "asr-1",
        "kind": "asr",
        "source": "en",
        "audio": "sample.wav",
        "expected": "good morning everyone",
        "alternatives": ["good morning"],
    }]

    report = evaluate(
        cases,
        mock_providers("good morning"),
    )

    assert report["passed"] == 1
    assert report["cases"][0]["wer"] == 0.0


def test_language_report():
    cases = [
        translation_case(id="es-1"),
        translation_case(id="es-2"),
        translation_case(
            id="fr-1",
            target="fr",
            expected="Bonjour",
        ),
    ]

    providers = mock_providers("Hola")

    providers.translator.translate.side_effect = [
        "Hola",
        "Wrong",
        RuntimeError("Provider failure"),
    ]

    report = evaluate(cases, providers)

    spanish = report["by_language"]["translation:en->es"]
    french = report["by_language"]["translation:en->fr"]

    assert spanish["total"] == 2
    assert spanish["passed"] == 1
    assert spanish["exact_match_rate"] == 0.5

    assert french["total"] == 1
    assert french["errors"] == 1

    assert report["total"] == 3
    assert report["passed"] == 1
    assert report["errors"] == 1


def test_bundled_multilingual_dataset():
    path = (
        Path(__file__).resolve().parents[2]
        / "src/dubforge/evals/data/multilingual.json"
    )

    cases = load_cases(path)

    assert len(cases) == 12
    assert {case["target"] for case in cases} == {
        "hi", "es", "fr"
    }

    for language in ("hi", "es", "fr"):
        assert sum(
            case["target"] == language
            for case in cases
        ) == 4

    assert all(
        case["review_status"] == "pending"
        for case in cases
    )


@pytest.mark.parametrize(
    "alternatives,expected_exit",
    [
        (["Hola mundo"], 0),
        (["Incorrect reference"], 1),
    ],
)
def test_cli_regression_gate(
    tmp_path, alternatives, expected_exit
):
    cases = [
        translation_case(
            text="Hello world",
            expected="Different reference",
            alternatives=alternatives,
        )
    ]

    path = save_dataset(tmp_path, cases)

    assert main([
        "eval",
        "--provider", "demo",
        "--dataset", str(path),
        "--min-score", "1.0",
    ]) == expected_exit
