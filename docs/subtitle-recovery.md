# Recoverable subtitle export

DubForge preserves completed video output when
subtitle publication fails.

## Standard usage

    dubforge dub input.mp4 hi --allow-network --subtitles output.srt

## Failure recovery

If subtitle publication fails after video generation,
the CLI reports:

- video_status: succeeded
- subtitle_status: failed
- recovery_srt: path to saved subtitle content

The command returns a nonzero exit code to indicate
that the requested subtitle export failed.

## Retry subtitle export

    dubforge retry-subtitles recovery.srt --output output.srt

No transcription, translation, synthesis or video
rendering is repeated.

Use --overwrite only when replacing an existing
subtitle file is intended.

## Safety

- Atomic subtitle publication.
- Existing files preserved unless overwrite is enabled.
- Partial temporary files cleaned up.
- Completed video remains unchanged.
- Recovery files retained when publication fails.

## Limitations

Recovery requires sufficient storage and write access
to the video output directory.

If recovery file creation fails, the video is preserved,
but subtitle data may be unavailable for retry.

No-overwrite publication requires hard-link support.

Recovery files contain translated text. Delete them
manually after successful retry if no longer needed.

SQLite job status continues to represent video dubbing,
while subtitle publication status is reported separately.
