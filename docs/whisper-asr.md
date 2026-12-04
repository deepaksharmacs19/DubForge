# Local Whisper speech recognition

DubForge supports optional local speech recognition
through faster-whisper.

## Installation

    python -m pip install -e ".[online,whisper]"

## Model preparation

Download a compatible multilingual CTranslate2 Whisper
model, such as SYSTRAN/faster-whisper-base, separately.

Store the complete model in a local directory outside
the Git repository.

The adapter requires model.bin, config.json and
tokenizer.json and does not intentionally download
models during transcription.

## Usage

    dubforge dub input.mp4 hi --allow-network --whisper-model C:\Models\whisper-base

## Implementation

- CPU inference with INT8 computation.
- Lazy model initialization.
- Model reuse across audio segments.
- Regional language code normalization.
- Optional dependencies.
- Mocked tests without model downloads.

## Limitations

Only speech recognition runs locally. Translation
and text-to-speech still use external Google services.

The allow-network flag remains mandatory for this
provider bundle.

Model performance depends on CPU, memory and model size.
