# DubForge

A modular Python toolkit for translating the spoken audio of a video and creating a dubbed MP4. Derived from a single-file video voice translator supplied by the project owner.

**Status:** v0.1.0 development baseline. Online providers are experimental. The offline demo uses canned text and a tone, not actual speech or translation.

## Features

- Chunked audio extraction and provider-independent transcription, translation and TTS.
- Explicit source/target languages; silence padding and time compression of long speech.
- Original video duration is retained within normal frame/container rounding; dubbed audio replaces the original track.
- Optional translated SRT sidecar and local SQLite job history.
- Offline smoke evaluations and FFmpeg integration tests.

## Installation

Python 3.10+ and FFmpeg/FFprobe on PATH (including libx264). On Windows, `winget install Gyan.FFmpeg` is one option; reopen the terminal afterward. On Ubuntu: `sudo apt install ffmpeg`.

```sh
python -m venv .venv
```

Activate on Windows PowerShell: `.\.venv\Scripts\Activate.ps1`. On Unix: `source .venv/bin/activate`.

```sh
python -m pip install -e ".[online,dev]"
ffmpeg -version
ffprobe -version
```

## Real video dubbing

```sh
dubforge dub input.mp4 hi --source-lang en-US --output dubbed.mp4 --subtitles dubbed.srt --db jobs.db --allow-network
```

Google Speech Recognition, googletrans and gTTS are retained as adapters. Audio and text leave the computer when using them. These network services are unofficial/consumer-facing integrations, may fail or rate-limit, and have no availability guarantee. Only process media you have permission to use. No voice cloning is provided.

## Offline development

```sh
python -m pip install -e ".[dev]"
python scripts/create_demo_video.py demo.mp4
dubforge dub demo.mp4 hi --provider demo --output demo-dub.mp4 --db jobs.db
dubforge jobs --db jobs.db
dubforge eval
python -m pytest --cov=dubforge
```

Demo outputs are deliberately synthetic. Passing demo evals does not establish real model quality. `dubforge eval --dataset path/to/cases.json` accepts custom translation and ASR cases; add `--provider google --allow-network` for online evaluation.

## Architecture

```mermaid
flowchart TD
 CLI --> Pipeline
 Pipeline --> Probe
 Pipeline --> Segments
 Segments --> ASR
 ASR --> Translation
 Translation --> TTS
 TTS --> Alignment
 Alignment --> Mux
 Pipeline --> SQLite[Optional job history]
 Pipeline --> SRT[Optional SRT sidecar via CLI]
 Harness --> ASR
 Harness --> Translation
```

See [architecture](docs/architecture.md), [provider guide](docs/providers.md), [evaluation guide](docs/evaluation.md) and [contribution backlog](docs/contribution-backlog.md).

## Known limitations

Fixed-duration chunks can split words, no speaker diarization, lip sync or background music separation. Speech may sound rushed if target text is longer. Translation exact match is a smoke metric, not semantic quality. Unknown speech is treated as silence. Online providers have not been exercised in the build environment. See the roadmap for meaningful improvements.

## License and publication

MIT is proposed in `LICENSE.template`. Before publishing, confirm ownership and third-party rights, replace the copyright placeholder, and rename to `LICENSE`. The template is not an assertion that the source owner has already granted a license. Repository name is provisional; check availability before release.

## Silence-aware segmentation

Use the optional silence-aware mode to prefer natural audio pauses
when selecting segment boundaries.

    dubforge dub input.mp4 hi --allow-network --silence-aware

The detector uses a -35 dB threshold and a minimum silence duration
of 0.25 seconds. When no suitable pause is detected, fixed-duration
segmentation is used.

This feature is heuristic and does not guarantee perfect word
or sentence boundaries.
