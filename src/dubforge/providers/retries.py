import re
import ssl
from time import sleep
from urllib.error import URLError


TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}


def exception_chain(error):
    pending = [error]
    seen = set()

    while pending:
        current = pending.pop()

        if id(current) in seen:
            continue

        seen.add(id(current))
        yield current

        if current.__cause__ is not None:
            pending.append(current.__cause__)
        elif not current.__suppress_context__:
            if current.__context__ is not None:
                pending.append(current.__context__)

        if isinstance(current, URLError):
            if isinstance(current.reason, BaseException):
                pending.append(current.reason)


def status_code(error, googletrans=False):
    candidates = [
        getattr(error, "status_code", None),
        getattr(error, "code", None),
        getattr(
            getattr(error, "response", None),
            "status_code", None
        ),
        getattr(
            getattr(error, "rsp", None),
            "status_code", None
        ),
    ]

    for value in candidates:
        if isinstance(value, int) and 100 <= value <= 599:
            return value

    if googletrans and type(error) is Exception:
        match = re.fullmatch(
            r'Unexpected status code "(\d{3})" from .+',
            str(error),
        )
        if match:
            return int(match.group(1))

    return None


def is_transient(error, googletrans=False):
    chain = list(exception_chain(error))

    for current in chain:
        status = status_code(current, googletrans)

        if status is not None:
            return status in TRANSIENT_STATUS

    if any(isinstance(e, ssl.SSLError) for e in chain):
        return False

    network_types = (TimeoutError, ConnectionError)

    try:
        import httpx
        network_types += (
            httpx.TimeoutException,
            httpx.NetworkError,
        )
    except ImportError:
        pass

    try:
        import requests

        if any(
            isinstance(e, requests.exceptions.SSLError)
            for e in chain
        ):
            return False

        network_types += (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
        )
    except ImportError:
        pass

    return any(
        isinstance(e, network_types) for e in chain
    )


def retry_call(operation, *, googletrans=False):
    """Run an operation with at most three attempts."""

    for attempt in range(3):
        try:
            return operation()

        except Exception as exc:
            if attempt == 2 or not is_transient(
                exc, googletrans
            ):
                raise

            sleep(2 ** attempt)
