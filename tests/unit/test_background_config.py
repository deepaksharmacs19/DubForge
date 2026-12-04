import pytest

from dubforge.cli import parser
from dubforge.config import DubConfig
from dubforge.errors import ValidationError


@pytest.mark.parametrize(
    "volume",
    [-0.1, 1.1, float("nan"), float("inf"), float("-inf")],
)
def test_invalid_background_volume(volume):
    with pytest.raises(
        ValidationError, match="background_volume"
    ):
        DubConfig(
            background_volume=volume
        ).validate()


@pytest.mark.parametrize(
    "volume", [0.0, 0.25, 1.0]
)
def test_valid_background_volume(volume):
    DubConfig(
        background_volume=volume
    ).validate()


def test_cli_background_volume():
    args = parser().parse_args([
        "dub", "input.mp4", "hi",
        "--background-volume", "0.25",
    ])

    assert args.background_volume == 0.25

    defaults = parser().parse_args([
        "dub", "input.mp4", "hi"
    ])

    assert defaults.background_volume == 0.0
