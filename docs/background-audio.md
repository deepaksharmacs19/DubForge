# Background audio mixing

DubForge optionally mixes the original audio with
the generated dubbed audio.

## Usage

    dubforge dub input.mp4 hi --allow-network --background-volume 0.2

## Volume settings

- 0.0: Disable background mixing (default).
- 0.2: Original audio receives 20 percent relative weight.
- 0.5: Original audio receives 50 percent relative weight.
- 1.0: Equal input weights.

FFmpeg normalizes the mixed audio to reduce clipping.
Both inputs are padded to preserve output duration.
The mixed track uses stereo audio.

## Limitations

This feature does not perform source separation.
Original dialogue may remain audible alongside
the translated speech.

The volume setting represents relative signal gain,
not perceived loudness.

Inputs with unusual audio timestamp offsets may
require additional synchronization handling.

## Testing

Synthetic 220 Hz and 440 Hz audio signals verify
that original and dubbed audio are present when
mixing is enabled.
