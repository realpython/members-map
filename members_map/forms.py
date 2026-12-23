import hmac
import re
import secrets
import unicodedata

from flask import abort, request, session

MAX_LOCATION_LENGTH = 200
MAX_NICKNAME_LENGTH = 50


LINK_PATTERN = re.compile(
    r"https?://|www\.|\.(com|net|org|io|ru|xyz|info|biz)\b", re.IGNORECASE
)
EMAIL_PATTERN = re.compile(r"\S+@\S+\.\w{2,}")
# Stacked accents ("Zalgo text"). Real scripts rarely need more than three
# combining marks on one letter.
MAX_COMBINING_RUN = 3
ZERO_WIDTH_JOINER = "\u200d"  # Keeps emoji like 👩‍💻 in one piece


def clean_text(raw: str | None) -> str:
    """Normalize Unicode, drop invisible characters, collapse whitespace."""
    text = unicodedata.normalize("NFKC", raw or "")
    text = "".join(
        ch
        for ch in text
        if ch == ZERO_WIDTH_JOINER
        or ch.isspace()
        or not unicodedata.category(ch).startswith("C")
    )
    return " ".join(text.split())


def _too_many_combining_marks(text: str) -> bool:
    run = 0
    for ch in text:
        run = run + 1 if unicodedata.category(ch).startswith("M") else 0
        if run > MAX_COMBINING_RUN:
            return True
    return False


def _text_error(text: str, field: str, max_length: int) -> str | None:
    if len(text) > max_length:
        return f"{field} can be at most {max_length} characters."
    if EMAIL_PATTERN.search(text):
        return (
            f"{field} can't contain an email address, because the map is "
            "public."
        )
    if LINK_PATTERN.search(text):
        return f"{field} can't contain links."
    if _too_many_combining_marks(text):
        return f"{field} has too many stacked accent marks."
    if text and not any(ch.isalnum() for ch in text):
        return f"{field} needs at least one letter or number."
    return None


def validation_error(location: str, nickname: str | None) -> str | None:
    """Expects text that already went through clean_text."""
    return _text_error(
        location, "Location", MAX_LOCATION_LENGTH
    ) or _text_error(nickname or "", "Nickname", MAX_NICKNAME_LENGTH)


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf() -> None:
    sent = request.form.get("csrf", "")
    expected = session.get("csrf")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400, "Form expired, please reload the page and try again.")
