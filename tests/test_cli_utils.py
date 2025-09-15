import pytest

from tapioca.cli import redact_api_key


def test_redact_api_key_empty():
    assert redact_api_key("") == ""


@pytest.mark.parametrize(
    "key,expected",
    [
        ("a", "****"),
        ("abc", "****"),
        ("abcd", "****"),
        ("abcde", "ab....de"),
        ("abcdefghijkl", "ab....kl"),
    ],
)
def test_redact_api_key_various(key, expected):
    assert redact_api_key(key) == expected

