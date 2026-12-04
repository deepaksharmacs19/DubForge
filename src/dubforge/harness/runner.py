from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

from ..providers.base import Providers
from ..evals.dataset import case_references
from ..evals.metrics import exact_match, word_error_rate


@dataclass(frozen=True)
class CaseResult:
    id: str
    exact: bool
    wer: float | None
    latency_ms: float
    error: str | None = None


def summarize(results: list[CaseResult]) -> dict:
    passed = sum(result.exact for result in results)

    return {
        "total": len(results),
        "passed": passed,
        "errors": sum(
            result.error is not None
            for result in results
        ),
        "exact_match_rate": passed / len(results),
    }


def language_group(case: dict) -> str:
    kind = case.get("kind", "unknown")
    source = case.get("source", "unknown")

    if kind == "translation":
        return f"translation:{source}->{case.get('target', 'unknown')}"

    return f"{kind}:{source}"


def evaluate(cases: list[dict], providers: Providers) -> dict:
    """Evaluate providers against one or more accepted references."""

    if not cases:
        raise ValueError("Empty evaluation dataset")

    results = []
    groups = {}

    for case in cases:
        start = perf_counter()

        try:
            kind = case["kind"]
            references = case_references(case)

            if kind == "translation":
                actual = providers.translator.translate(
                    case["text"],
                    case["source"],
                    case["target"],
                )

            elif kind == "asr":
                actual = providers.transcriber.transcribe(
                    Path(case["audio"]),
                    case["source"],
                )

            else:
                raise ValueError("Unsupported case kind")

            if not isinstance(actual, str):
                raise ValueError("Provider response must be text")

            matched = any(
                exact_match(reference, actual)
                for reference in references
            )

            wer = (
                min(
                    word_error_rate(reference, actual)
                    for reference in references
                )
                if kind == "asr"
                else None
            )

            result = CaseResult(
                case["id"],
                matched,
                wer,
                (perf_counter() - start) * 1000,
            )

        except Exception as exc:
            result = CaseResult(
                case["id"],
                False,
                None,
                (perf_counter() - start) * 1000,
                type(exc).__name__,
            )

        results.append(result)

        group = language_group(case)
        groups.setdefault(group, []).append(result)

    return {
        **summarize(results),
        "by_language": {
            name: summarize(items)
            for name, items in sorted(groups.items())
        },
        "cases": [
            asdict(result) for result in results
        ],
    }
