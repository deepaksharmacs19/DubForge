import errno
import logging
import os
import shutil
from pathlib import Path


log = logging.getLogger(__name__)

UNSUPPORTED_LINK_ERRORS = {
    errno.ENOSYS,
    errno.ENOTSUP,
    errno.EOPNOTSUPP,
    errno.EXDEV,
    errno.EPERM,
}

UNSUPPORTED_WINDOWS_ERRORS = {1, 17, 50}


def unsupported_hard_link(error: OSError) -> bool:
    if isinstance(error, FileExistsError):
        return False

    return (
        error.errno in UNSUPPORTED_LINK_ERRORS
        or getattr(error, "winerror", None)
        in UNSUPPORTED_WINDOWS_ERRORS
    )


def exclusive_copy(source: Path, output: Path):
    """Copy without overwriting an existing destination."""

    created = False
    identity = None

    try:
        with source.open("rb") as original:
            with output.open("xb") as destination:
                created = True
                identity = os.fstat(destination.fileno())

                shutil.copyfileobj(
                    original,
                    destination,
                    length=1024 * 1024,
                )

                destination.flush()
                os.fsync(destination.fileno())

    except BaseException:
        if created:
            try:
                current = output.lstat()

                if identity is not None and os.path.samestat(
                    identity, current
                ):
                    output.unlink()

            except FileNotFoundError:
                pass

            except OSError:
                log.warning(
                    "Could not clean incomplete output: %s",
                    output,
                )

        raise


def publish_output(
    source: Path,
    output: Path,
    overwrite: bool = False,
):
    """Publish a completed staged file safely."""

    if overwrite:
        os.replace(source, output)
        return

    try:
        os.link(source, output)

    except OSError as exc:
        if not unsupported_hard_link(exc):
            raise

        log.warning(
            "Hard link unavailable; using exclusive copy"
        )

        exclusive_copy(source, output)
