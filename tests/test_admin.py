import base64
import re

import pytest

from members_map import db

PASSWORD = "s3cret"


def auth(password: str = PASSWORD) -> dict:
    token = base64.b64encode(f"admin:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


@pytest.fixture
def admin_app(app):
    app.config["ADMIN_PASSWORD"] = PASSWORD
    return app


@pytest.fixture
def csrf(admin_app, client):
    client.get("/admin/", headers=auth())
    with client.session_transaction() as session:
        return session["csrf"]


def pins(app) -> list[db.Pin]:
    with app.app_context():
        return db.all_pins()


def test_admin_is_hidden_without_password(client):
    assert client.get("/admin/").status_code == 404
    assert client.get("/admin/export.json").status_code == 404


@pytest.mark.parametrize("headers", [{}, auth("wrong")])
def test_admin_requires_password(admin_app, client, headers):
    response = client.get("/admin/", headers=headers)

    assert response.status_code == 401
    assert "Basic" in response.headers["WWW-Authenticate"]


def test_admin_lists_pins_newest_first(admin_app, client, add_pin):
    add_pin(location="Berlin, Germany", nickname="Ada")
    add_pin(location="Lima, Peru")

    html = client.get("/admin/", headers=auth()).text

    assert "2 pins" in html
    assert html.index("Lima, Peru") < html.index("Berlin, Germany")
    assert 'value="Ada"' in html
    assert re.search(r'name="csrf" value="[^"]+"', html)


def test_admin_escapes_nicknames(admin_app, client, add_pin):
    add_pin(nickname='"><script>alert(1)</script>')

    html = client.get("/admin/", headers=auth()).text

    assert "<script>alert(1)" not in html


def test_edit_pin(admin_app, client, add_pin, csrf):
    add_pin(nickname="badword")
    [pin] = pins(admin_app)

    response = client.post(
        f"/admin/pins/{pin.id}",
        data={"csrf": csrf, "location": "Berlin", "nickname": " Ada "},
        headers=auth(),
        follow_redirects=True,
    )

    assert f"Pin {pin.id} updated" in response.text
    [updated] = pins(admin_app)
    assert (updated.location, updated.nickname) == ("Berlin", "Ada")
    assert (updated.latitude, updated.longitude) == (52.5, 13.4)


def test_edit_pin_can_clear_nickname(admin_app, client, add_pin, csrf):
    add_pin(nickname="Ada")
    [pin] = pins(admin_app)

    client.post(
        f"/admin/pins/{pin.id}",
        data={"csrf": csrf, "location": "Berlin", "nickname": ""},
        headers=auth(),
    )

    assert pins(admin_app)[0].nickname is None


def test_edit_pin_rejects_empty_location(admin_app, client, add_pin, csrf):
    add_pin()
    [pin] = pins(admin_app)

    response = client.post(
        f"/admin/pins/{pin.id}",
        data={"csrf": csrf, "location": " ", "nickname": ""},
        headers=auth(),
        follow_redirects=True,
    )

    assert "Location can&#39;t be empty" in response.text
    assert pins(admin_app)[0].location == "Berlin, Germany"


def test_delete_selected_pins(admin_app, client, add_pin, csrf):
    for location in ("Berlin", "Lima", "Oslo"):
        add_pin(location=location)
    berlin, lima, _ = pins(admin_app)

    response = client.post(
        "/admin/pins/delete",
        data={"csrf": csrf, "id": [berlin.id, lima.id]},
        headers=auth(),
        follow_redirects=True,
    )

    assert "Deleted 2 pins" in response.text
    assert [p.location for p in pins(admin_app)] == ["Oslo"]


def test_delete_nothing_selected(admin_app, client, add_pin, csrf):
    add_pin()

    response = client.post(
        "/admin/pins/delete",
        data={"csrf": csrf, "id": ["", "abc"]},
        headers=auth(),
        follow_redirects=True,
    )

    assert "No pins selected" in response.text
    assert len(pins(admin_app)) == 1


@pytest.mark.parametrize("token", [None, "forged"])
def test_posts_require_csrf_token(admin_app, client, add_pin, csrf, token):
    add_pin()
    [pin] = pins(admin_app)
    data = {"id": pin.id, **({"csrf": token} if token else {})}

    response = client.post("/admin/pins/delete", data=data, headers=auth())

    assert response.status_code == 400
    assert len(pins(admin_app)) == 1


@pytest.mark.parametrize("data", [{}, {"csrf": ""}])
@pytest.mark.parametrize("path", ["/admin/pins/delete", "/admin/pins/1"])
def test_posts_without_session_cookie_are_rejected(
    admin_app, client, add_pin, path, data
):
    # Browsers can leave the session cookie out of a cross-site POST but
    # still send the saved basic auth login
    add_pin()
    [before] = pins(admin_app)

    response = client.post(
        path,
        data={"id": before.id, "location": "Hacked", **data},
        headers=auth(),
    )

    assert response.status_code == 400
    assert pins(admin_app) == [before]


def test_admin_shows_flags_and_unchecked_notice(admin_app, client, add_pin):
    add_pin(location="Atlantic", country="")
    add_pin(location="Berlin", country="Germany")
    add_pin(location="Berlin", country="Germany")
    add_pin(location="Lima", nickname="www.spam.example", country="Peru")
    add_pin(location="Oslo")

    html = client.get("/admin/", headers=auth()).text

    assert "Flagged (3)" in html
    assert "Not in a country (1)" in html
    assert "Duplicate (1)" in html
    assert "Contains a link (1)" in html
    assert "Pins not checked for a country yet: 1." in html
    assert 'data-flags="not in a country"' in html


def test_export_json(admin_app, client, add_pin):
    add_pin(nickname="Ada")

    response = client.get("/admin/export.json", headers=auth())

    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]
    [row] = response.get_json()
    assert row["location"] == "Berlin, Germany"
    assert row["nickname"] == "Ada"
    assert (row["latitude"], row["longitude"]) == (52.5, 13.4)
    assert row["id"] and row["created"]


def test_old_export_url_is_gone(admin_app, client):
    assert client.get("/export/json", headers=auth()).status_code == 404
