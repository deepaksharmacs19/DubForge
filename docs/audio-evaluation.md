# Audio intelligibility and duration drift evaluation

DubForge provides an evaluation command for rendered videos.

## Offline evaluation

    dubforge eval-audio dubbed.mp4 --reference reference.txt --hypothesis recognized.txt

The reference must contain an independently prepared
ground-truth transcript.

The hypothesis must contain a transcript obtained from
the evaluated audio by an independent recognizer or
manual transcription.

## Online ASR evaluation

    dubforge eval-audio dubbed.mp4 --reference reference.txt --asr google --language hi-IN --allow-network

Online ASR is restricted to clips of at most 30 seconds.
Audio is converted to mono 16 kHz PCM before recognition.

Explicit consent is required before sending audio
to the external recognition service.

## Metrics

WER:
Word-level edit distance divided by reference word count.

CER:
Character-level edit distance divided by reference
character count. Whitespace is excluded.

Both metrics use the existing Unicode normalization.
CER counts Unicode code points, not grapheme clusters.
WER and CER may exceed 1 when insertions are numerous.

Duration drift:
Absolute difference between the first audio and video
stream durations, expressed in milliseconds.

Missing stream durations cause an explicit failure.

## Default thresholds

- Maximum WER: 0.20
- Maximum CER: 0.15
- Maximum duration drift: 80 milliseconds

These are configurable engineering defaults,
not universally validated speech-quality standards.

## Custom thresholds

    dubforge eval-audio dubbed.mp4 --reference reference.txt --hypothesis recognized.txt --max-wer 0.25 --max-cer 0.20 --max-drift-ms 100

## Pass/fail policy

All metric checks must pass.

Exit code 0 indicates successful evaluation.
Exit code 1 indicates a failed check or evaluation error.

Reports are emitted as JSON.

## Fixture methodology

Use self-recorded or appropriately licensed speech clips
with independently verified reference transcripts.

Do not reuse the reference transcript as the hypothesis
to claim real recognition accuracy.

Record language, speaker characteristics, source license,
ASR configuration and evaluation thresholds.

Automated tests use synthetic media and mocked ASR.
They do not establish production speech quality.

## Limitations

Recognition errors can be caused by either poor audio
or limitations of the recognizer.

Duration drift does not measure word-level lip sync,
stream start offsets, internal pauses or semantic accuracy.

Human listening tests remain necessary for naturalness
and pronunciation assessment.
