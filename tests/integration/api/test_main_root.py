"""Tests for GET /, the root page (api/main.py, #77)."""

from sqlalchemy.exc import OperationalError

from api import main
from api.config import settings

# What the driver says when the database refuses the connection — the kind of
# text that must not reach an anonymous caller.
REFUSAL = (
    'connection to server at "postgres" (172.18.0.2), port 5432 failed: '
    'FATAL:  password authentication failed for user "beehive_user"'
)


def test_the_root_is_a_page_naming_the_server_and_its_version(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-store"
    assert settings.API_TITLE in response.text
    assert settings.API_VERSION in response.text
    assert "connesso" in response.text
    assert "$" not in response.text  # every placeholder was filled


def test_the_root_page_escapes_what_it_shows(client, monkeypatch):
    monkeypatch.setattr(settings, "API_DESCRIPTION", "<script>alert(1)</script>")

    response = client.get("/")

    assert "<script>alert(1)</script>" not in response.text
    assert "&lt;script&gt;" in response.text


def test_an_outage_shows_on_the_root_page_without_its_details(client, fake_db, caplog):
    fake_db(main, error=OperationalError("SELECT 1", {}, Exception(REFUSAL)))

    response = client.get("/")

    assert response.status_code == 200
    assert "non raggiungibile" in response.text
    assert "beehive_user" not in response.text
    assert "172.18.0.2" not in response.text
    assert "beehive_user" in caplog.text


def test_the_root_page_is_not_part_of_the_api_contract(client):
    assert "/" not in client.get("/openapi.json").json()["paths"]
