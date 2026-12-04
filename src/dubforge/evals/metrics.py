import unicodedata

def normalize(text: str) -> str:
    return " ".join("".join(" " if unicodedata.category(c).startswith("P") else c
                            for c in unicodedata.normalize("NFC", text).casefold()).split())

def edit_distance(reference: list[str], hypothesis: list[str]) -> int:
    previous = list(range(len(hypothesis) + 1))
    for i, a in enumerate(reference, 1):
        current = [i]
        for j, b in enumerate(hypothesis, 1):
            current.append(min(previous[j] + 1, current[-1] + 1, previous[j-1] + (a != b)))
        previous = current
    return previous[-1]

def word_error_rate(reference: str, hypothesis: str) -> float:
    ref, hyp = normalize(reference).split(), normalize(hypothesis).split()
    return edit_distance(ref, hyp) / max(1, len(ref))

def exact_match(reference: str, hypothesis: str) -> bool:
    return normalize(reference) == normalize(hypothesis)


def character_error_rate(reference: str, hypothesis: str) -> float:
    """Normalized character edit distance, excluding whitespace."""

    ref = list("".join(normalize(reference).split()))
    hyp = list("".join(normalize(hypothesis).split()))

    return edit_distance(ref, hyp) / max(1, len(ref))
