"""The home page and the "which environment am I on?" logic.

The same build runs locally, on UAT and in production, and the address decides
which. These tests pretend to be each address (by setting the Host header) and
check that each one gets the right page, banner and links. A mistake here could
send UAT testers to the live site, or show the UAT banner on the real one.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import BANNERS, app

client = TestClient(app)


def get(host: str, path: str = "/", **headers):
    return client.get(path, headers={"host": host, **headers})


def test_health_is_ok():
    r = get("bridgelanelabs.com", "/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.mark.parametrize("host", ["bridgelanelabs.com", "www.bridgelanelabs.com"])
def test_production_home_is_served_as_written(host):
    r = get(host)
    assert r.status_code == 200
    assert "Bridge Lane Labs" in r.text
    assert BANNERS["uat"] not in r.text and BANNERS["local"] not in r.text
    assert 'href="https://diyreal.bridgelanelabs.com' in r.text


def test_uat_home_has_banner_and_uat_links():
    r = get("uat.bridgelanelabs.com")
    assert r.status_code == 200
    assert BANNERS["uat"] in r.text
    assert 'href="https://uat-diyreal.bridgelanelabs.com' in r.text
    assert 'href="https://diyreal.bridgelanelabs.com' not in r.text


def test_local_home_has_banner_and_local_links():
    r = get("localhost:8100")
    assert r.status_code == 200
    assert BANNERS["local"] in r.text
    assert 'href="http://diyreal.localhost:8100' in r.text


def test_forwarded_host_wins_over_host():
    # Cloudflare's tunnel forwards the real address in X-Forwarded-Host.
    r = get("localhost:8000", **{"x-forwarded-host": "uat.bridgelanelabs.com"})
    assert BANNERS["uat"] in r.text


@pytest.mark.parametrize(
    "host, name",
    [
        ("diyreal.bridgelanelabs.com", "DIY REAL"),
        ("spadesys.net", "Spadesys"),
        ("www.cloudco-op.com", "Cloud Co-op"),
        ("uat-dentlines.bridgelanelabs.com", "Dent Lines"),
        ("rantface.localhost:8100", "Rant Face"),
    ],
)
def test_projects_without_a_site_get_coming_soon(host, name):
    r = get(host)
    assert r.status_code == 200
    assert name in r.text
    assert "{{name}}" not in r.text and "{{about}}" not in r.text


def test_coming_soon_on_uat_has_uat_banner_only():
    r = get("uat-diyreal.bridgelanelabs.com")
    assert BANNERS["uat"] in r.text
    r = get("diyreal.bridgelanelabs.com")
    assert BANNERS["uat"] not in r.text


def test_assets_are_served():
    r = get("bridgelanelabs.com", "/assets/skyline-logo.svg")
    assert r.status_code == 200


def test_unknown_page_is_404():
    assert get("bridgelanelabs.com", "/no-such-page-here").status_code == 404
