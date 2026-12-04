import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def stage_srt(
    content: str,
    directory: Path,
    prefix: str = "dubforge-subtitle-",
) -> Path:
    """Write complete subtitle content to a temporary file."""

    path = None

    try:
        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=prefix,
            suffix=".srt",
            dir=directory,
            delete=False,
        ) as handle:
            path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())

        return path

    except BaseException:
        if path is not None:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass

        raise


def save_recovery_srt(
    content: str,
    video: Path,
) -> Path:
    """Preserve subtitles next to the completed video."""

    return stage_srt(
        content,
        video.resolve().parent,
        prefix="dubforge-recovery-",
    )


def publish_srt(
    content: str,
    destination: Path,
    overwrite: bool = False,
):
    """Publish complete subtitle content atomically."""

    temporary = stage_srt(
        content,
        destination.resolve().parent,
    )

    try:
        if overwrite:
            os.replace(temporary, destination)
        else:
            os.link(temporary, destination)

    finally:
        temporary.unlink(missing_ok=True)


def retry_subtitles(
    recovery: Path,
    destination: Path,
    overwrite: bool = False,
):
    """Export saved subtitles without repeating dubbing."""

    if not recovery.is_file():
        raise ValueError(
            "Recovery subtitle file does not exist"
        )

    if (
        recovery.suffix.lower() != ".srt"
        or destination.suffix.lower() != ".srt"
    ):
        raise ValueError(
            "Recovery and destination must use .srt"
        )

    if recovery.resolve() == destination.resolve():
        raise ValueError(
            "Recovery and destination must differ"
        )

    if not destination.parent.is_dir():
        raise ValueError(
            "Subtitle output directory does not exist"
        )

    content = recovery.read_text(
        encoding="utf-8-sig"
    )

    publish_srt(
        content,
        destination,
        overwrite=overwrite,
    )
