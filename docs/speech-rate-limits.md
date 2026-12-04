# Speech-rate safety limits

DubForge can enforce a maximum speech acceleration
factor during audio alignment.

## Usage

    dubforge dub input.mp4 hi --allow-network --max-speech-rate 1.5

## Policy

- Without a configured limit, legacy behavior is preserved.
- A limit of 1.0 disables speech acceleration.
- A limit of 1.5 permits up to 50 percent acceleration.
- Short speech is padded rather than slowed.
- Speech requiring acceleration above the limit is rejected.
- Invalid or non-finite limits are rejected.

## Example

If generated speech lasts 8 seconds but the video
segment lasts 5 seconds, the required speed is 1.6x.

With a configured limit of 1.5x, processing fails
before the tempo filter is executed.

The pipeline records the failure and cleans up its
temporary media files.

## Limitations

The limit is based on probed audio duration rather
than measured speech intelligibility.

It does not guarantee natural pronunciation or
word-level synchronization.

FFmpeg sample-level alignment behavior remains unchanged.
No automatic translation shortening is performed.
