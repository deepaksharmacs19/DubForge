from pathlib import Path
from typing import Protocol, Callable
from dataclasses import dataclass

class Transcriber(Protocol):
    def transcribe(self, audio: Path, language: str) -> str: ...

class Translator(Protocol):
    def translate(self, text: str, source: str, target: str) -> str: ...

class Synthesizer(Protocol):
    def synthesize(self, text: str, language: str, output: Path) -> None: ...

@dataclass(frozen=True)
class Providers:
    transcriber: Transcriber
    translator: Translator
    synthesizer: Synthesizer
    validate_languages: Callable[[str, str], None] | None = None
