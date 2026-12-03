import hmac
import json
import logging

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from members_map import checks, db, forms

log = logging.getLogger(__name__)
bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
def require_password():
    password = current_app.config["ADMIN_PASSWORD"]
    if not password:
        abort(404)
    auth = request.authorization
    if auth is None or not hmac.compare_digest(
        (auth.password or "").encode(), password.encode()
    ):
        return Response(
            "Authentication required",
            401,
            {"WWW-Authenticate": 'Basic realm="members-map admin"'},
        )
    if request.method == "POST":
        forms.check_csrf()
    return None


@bp.get("/")
def pins():
    all_pins = db.all_pins()
    flags = checks.flag_pins(all_pins)
    counts = {
        flag: sum(flag in reasons for reasons in flags.values())
        for flag in checks.FLAGS
    }
    return render_template(
        "admin.html",
        pins=list(reversed(all_pins)),
        flags=flags,
        counts=counts,
        unchecked=sum(p.country is None for p in all_pins),
        csrf=forms.csrf_token(),
    )


@bp.post("/pins/<int:pin_id>")
def update_pin(pin_id: int):
    location = forms.clean_text(request.form.get("location"))
    nickname = forms.clean_text(request.form.get("nickname")) or None
    error = forms.validation_error(location, nickname)
    if not location:
        error = "Location can't be empty."
    if error:
        flash(f"Pin {pin_id}: {error}", "error")
    elif db.update_pin(pin_id, location, nickname):
        log.info("Admin updated pin %s: %r %r", pin_id, location, nickname)
        flash(f"Pin {pin_id} updated.", "success")
    else:
        flash(f"Pin {pin_id} doesn't exist anymore.", "error")
    return redirect(url_for("admin.pins"))


@bp.post("/pins/delete")
def delete_pins():
    ids = [int(i) for i in request.form.getlist("id") if i.isdigit()]
    if not ids:
        flash("No pins selected.", "error")
        return redirect(url_for("admin.pins"))
    deleted = db.delete_pins(ids)
    log.info("Admin deleted pins %s", ids)
    flash(f"Deleted {deleted} pin{'' if deleted == 1 else 's'}.", "success")
    return redirect(url_for("admin.pins"))


@bp.get("/export.json")
def export_json():
    pins = [
        {
            "id": p.id,
            "created": p.created.isoformat() if p.created else None,
            "location": p.location,
            "latitude": p.latitude,
            "longitude": p.longitude,
            "nickname": p.nickname,
            "country": p.country,
        }
        for p in db.all_pins()
    ]
    return Response(
        json.dumps(pins, indent=2, ensure_ascii=False),
        mimetype="application/json",
        headers={
            "Content-Disposition": "attachment; filename=members-map.json"
        },
    )
