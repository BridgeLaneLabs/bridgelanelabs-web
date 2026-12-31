"""The home page and the "which environment am I on?" logic.

The same build runs locally, on UAT and in production, and the address decides
which. These tests pretend to be each address (by setting the Host header) and
check that each one gets the right page, banner and links. A mistake here could
send UAT testers to the live site, or show the UAT banner on the real one.
"""
import re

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


def test_dev_proxy_home_links_have_no_port():
    # Through the shared dev proxy the address is the live one, ending in .localhost.
    r = get("bridgelanelabs.localhost")
    assert r.status_code == 200
    assert BANNERS["local"] in r.text
    assert "Take this lane" in r.text  # the home page, not a project page
    for project in ("vibecoding", "spadesys", "cloudcoop", "diyreal", "dentlines", "rantface"):
        assert f'href="http://{project}.bridgelanelabs.localhost"' in r.text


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
        ("rantface.bridgelanelabs.localhost", "Rant Face"),
    ],
)
def test_projects_without_a_site_get_coming_soon(host, name):
    r = get(host)
    assert r.status_code == 200
    assert name in r.text
    assert "{{" not in r.text


def test_coming_soon_on_uat_has_uat_banner_only():
    r = get("uat-diyreal.bridgelanelabs.com")
    assert BANNERS["uat"] in r.text
    r = get("diyreal.bridgelanelabs.com")
    assert BANNERS["uat"] not in r.text


def test_assets_are_served():
    r = get("bridgelanelabs.com", "/assets/bll-logo-green.svg")
    assert r.status_code == 200


def test_unknown_page_is_404():
    assert get("bridgelanelabs.com", "/no-such-page-here").status_code == 404


# Deke Teaches Vibe Coding: a lane whose page lives in this site (LANE_PAGES).
@pytest.mark.parametrize(
    "host, banner, home_link",
    [
        ("vibecoding.bridgelanelabs.com", None, 'href="https://bridgelanelabs.com"'),
        ("uat-vibecoding.bridgelanelabs.com", "uat", 'href="https://uat.bridgelanelabs.com"'),
        ("vibecoding.localhost:8100", "local", 'href="http://localhost:8100"'),
        ("vibecoding.bridgelanelabs.localhost", "local", 'href="http://bridgelanelabs.localhost"'),
    ],
)
def test_vibecoding_page_in_each_environment(host, banner, home_link):
    r = get(host)
    assert r.status_code == 200
    assert "Deke Teaches Vibe Coding" in r.text
    assert "The prerequisites" in r.text
    assert "https://discord.gg/WNnHPGBB7a" in r.text
    assert home_link in r.text
    for env, text in BANNERS.items():
        assert (text in r.text) == (env == banner)


def test_home_has_the_vibecoding_lane():
    assert 'href="https://vibecoding.bridgelanelabs.com"' in get("bridgelanelabs.com").text
    assert 'href="https://uat-vibecoding.bridgelanelabs.com"' in get("uat.bridgelanelabs.com").text


def test_diyreal_links_to_the_prerequisites():
    assert 'href="https://vibecoding.bridgelanelabs.com"' in get("diyreal.bridgelanelabs.com").text


# The green screen look: every page loads the shared theme and none brings back the old gold.
@pytest.mark.parametrize("host", ["bridgelanelabs.com", "vibecoding.bridgelanelabs.com", "diyreal.bridgelanelabs.com"])
def test_pages_use_the_shared_theme(host):
    text = get(host).text
    css = re.search(r'<link rel="stylesheet" href="/?(assets/bll-theme[.]css[^"]*)"', text)
    assert css and get(host, "/" + css.group(1)).status_code == 200
    assert "#f2b21b" not in text.lower()


def test_dent_lines_keeps_its_own_colours():
    assert 'class="dentlines"' in get("dentlines.bridgelanelabs.com").text
    assert 'class="diyreal"' in get("diyreal.bridgelanelabs.com").text


def test_vibecoding_lists_the_three_prerequisites():
    text = get("vibecoding.bridgelanelabs.com").text
    assert re.findall(r'class="title">([^<]+)', text) == ["Your dev environment", "The pipeline", "Hosting"]
    assert "These three episodes" in text
