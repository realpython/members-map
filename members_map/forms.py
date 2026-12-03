import hmac
import secrets

from flask import abort, request, session

MAX_LOCATION_LENGTH = 200
MAX_NICKNAME_LENGTH = 50


def clean_nickname(raw: str | None) -> str | None:
    return (raw or "").strip() or None


def validation_error(location: str, nickname: str | None) -> str | None:
    if len(location) > MAX_LOCATION_LENGTH:
        return "That location is too long."
    if nickname and len(nickname) > MAX_NICKNAME_LENGTH:
        return f"Nicknames can be at most {MAX_NICKNAME_LENGTH} characters."
    return None


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf() -> None:
    sent = request.form.get("csrf", "")
    if not hmac.compare_digest(sent, session.get("csrf", "")):
        abort(400, "Form expired, please reload the page and try again.")
