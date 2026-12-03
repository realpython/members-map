import pytest

from members_map.forms import clean_text, validation_error


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, ""),
        ("  Vancouver,\t\n Canada  ", "Vancouver, Canada"),
        ("Ｄａｎ", "Dan"),  # fullwidth letters
        ("Da​n", "Dan"),  # zero-width space
        ("‮evil", "evil"),  # right-to-left override
        ("bell\x07", "bell"),
        ("Zoë", "Zoë"),
        ("José", "José"),  # decomposed e + accent becomes one character
        ("👩‍💻 coder", "👩‍💻 coder"),
        ("北京, 中国", "北京, 中国"),
    ],
)
def test_clean_text(raw, expected):
    assert clean_text(raw) == expected


@pytest.mark.parametrize(
    "nickname",
    [None, "Ada", "Zoë", "李雷", "Đặng Thị", "👩‍💻 Ada", "@ada_codes"],
)
def test_reasonable_nicknames_are_accepted(nickname):
    assert validation_error("Berlin, Germany", nickname) is None


@pytest.mark.parametrize(
    ("nickname", "message"),
    [
        ("n" * 51, "at most 50 characters"),
        ("http://spam.example", "can't contain links"),
        ("www.spam.example", "can't contain links"),
        ("buy-pills.com", "can't contain links"),
        ("me@example.org", "email address"),
        ("Z͓͔͑͒a", "stacked accent marks"),
        ("!!!***", "at least one letter or number"),
        ("🔥🔥🔥", "at least one letter or number"),
    ],
)
def test_bad_nicknames_are_rejected(nickname, message):
    error = validation_error("Berlin, Germany", nickname)

    assert error is not None
    assert error.startswith("Nickname")
    assert message in error


def test_bad_locations_are_rejected():
    assert "Location can't contain links" in validation_error(
        "visit https://spam.example", None
    )
