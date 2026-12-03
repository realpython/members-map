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


def test_delete_pin(admin_app, client, add_pin, csrf):
    add_pin(location="Berlin")
    add_pin(location="Lima")
    berlin, _ = pins(admin_app)

    response = client.post(
        f"/admin/pins/{berlin.id}/delete",
        data={"csrf": csrf},
        headers=auth(),
        follow_redirects=True,
    )

    assert f"Pin {berlin.id} deleted" in response.text
    assert [p.location for p in pins(admin_app)] == ["Lima"]


def test_delete_missing_pin(admin_app, client, csrf):
    response = client.post(
        "/admin/pins/999/delete",
        data={"csrf": csrf},
        headers=auth(),
        follow_redirects=True,
    )

    assert "doesn&#39;t exist anymore" in response.text


@pytest.mark.parametrize("token", [None, "forged"])
def test_posts_require_csrf_token(admin_app, client, add_pin, csrf, token):
    add_pin()
    [pin] = pins(admin_app)
    data = {"csrf": token} if token else {}

    response = client.post(
        f"/admin/pins/{pin.id}/delete", data=data, headers=auth()
    )

    assert response.status_code == 400
    assert len(pins(admin_app)) == 1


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
