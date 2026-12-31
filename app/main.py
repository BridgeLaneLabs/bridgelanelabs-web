"""Bridge Lane Labs web: serves the lanes landing page plus a health check.

Addresses of projects that aren't built yet (for example diyreal.bridgelanelabs.com)
can point at this same site; they get a "coming soon" page instead of the home page.

The same build runs locally, in UAT and in production; the address a page was
reached on decides which. On UAT (uat.… / uat-<project>.bridgelanelabs.com) and
locally (localhost:<port> / <project>.localhost:<port>, or bridgelanelabs.localhost /
<project>.bridgelanelabs.localhost through the shared dev proxy), links to our own sites point at
the same environment and a banner says where you are, so nobody clicks through to
the live site by accident. Production pages are served exactly as written.
"""
import re
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

SITE_DIR = Path(__file__).resolve().parent.parent / "site"
HOME = (SITE_DIR / "index.html").open(encoding="utf-8", newline="").read()
COMING_SOON = (Path(__file__).resolve().parent / "coming_soon.html").read_text(encoding="utf-8")

# Lanes whose page lives in this site rather than in a project of its own.
# Project -> page, served at <project>.bridgelanelabs.com, uat-<project>.bridgelanelabs.com
# and <project>.localhost, the same as every other lane.
LANE_PAGES = {
    "vibecoding": (Path(__file__).resolve().parent / "vibecoding.html").read_text(encoding="utf-8"),
}

# Project -> (name people see, one line about it). Each project is reachable at
# <project>.bridgelanelabs.com, uat-<project>.bridgelanelabs.com and
# <project>.localhost, plus any own domain listed in PROJECT_OF below.
# Remove a line here once that project has its own site and tunnel.
_SOON = "Getting its own home here soon."
PLACEHOLDERS = {
    "diyreal": ("DIY REAL", 'Do-it-yourself hosted, real websites. Start with the prerequisites: '
                '<a href="https://vibecoding.bridgelanelabs.com">Deke Teaches Vibe Coding</a>.'),
    "dentlines": ("Dent Lines", _SOON),
    "rantface": ("Rant Face", _SOON),
    "spadesys": ("Spadesys", _SOON),
    "cloudcoop": ("Cloud Co-op", _SOON),
}
# Our live addresses -> project name ("" is this site). Any other
# <project>.bridgelanelabs.com counts as project <project>.
PROJECT_OF = {
    "bridgelanelabs.com": "",
    "www.bridgelanelabs.com": "",
    "spadesys.net": "spadesys",
    "www.spadesys.net": "spadesys",
    "cloudco-op.com": "cloudcoop",
    "www.cloudco-op.com": "cloudcoop",
}
_LINK = re.compile(r'href="https://([a-z0-9.-]+)')


def _banner(text: str, colours: str) -> str:
    return (
        '<div role="note" style="position:fixed;top:0;left:0;right:0;z-index:9999;'
        "padding:4px 12px;text-align:center;font:700 12px/1.4 system-ui,sans-serif;"
        f"letter-spacing:.14em;text-transform:uppercase;color:#10161a;background:{colours};"
        f'box-shadow:0 2px 6px rgba(0,0,0,.4)">{text}</div>'
    )


BANNERS = {
    "uat": _banner("UAT · test version, not the live site",
                   "repeating-linear-gradient(135deg,#f2b21b 0 14px,#e6a514 14px 28px)"),
    "local": _banner("Local · running on this computer",
                     "repeating-linear-gradient(135deg,#8fd3ff 0 14px,#7cc4f2 14px 28px)"),
}

app = FastAPI(title="Bridge Lane Labs", docs_url=None, redoc_url=None, openapi_url=None)


def _where(request: Request) -> tuple[str, str, str]:
    """(environment, project, port) for this request.

    prod:  bridgelanelabs.com, <project>.bridgelanelabs.com, spadesys.net, ...
    uat:   uat.bridgelanelabs.com, uat-<project>.bridgelanelabs.com
    local: localhost:<port>, <project>.localhost:<port> (browsers send *.localhost here)
           bridgelanelabs.localhost, <project>.bridgelanelabs.localhost (shared dev proxy, no port)
    """
    raw = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    raw = raw.split(",")[0].strip().lower()
    host, _, port = raw.partition(":")
    host = host.rstrip(".")
    if host in ("localhost", "127.0.0.1", "bridgelanelabs.localhost"):
        return "local", "", port
    if host.endswith(".bridgelanelabs.localhost"):
        return "local", host.removesuffix(".bridgelanelabs.localhost"), port
    if host.endswith(".localhost"):
        return "local", host.removesuffix(".localhost"), port
    if host == "uat.bridgelanelabs.com":
        return "uat", "", port
    if host.startswith("uat-") and host.endswith(".bridgelanelabs.com"):
        return "uat", host.removeprefix("uat-").removesuffix(".bridgelanelabs.com"), port
    if host in PROJECT_OF:
        return "prod", PROJECT_OF[host], port
    if host.endswith(".bridgelanelabs.com"):
        return "prod", host.removesuffix(".bridgelanelabs.com"), port
    return "prod", "", port


def _address(env: str, project: str, port: str) -> str:
    """Where project <project> lives in this environment (scheme + host)."""
    if env == "uat":
        return "https://" + (f"uat-{project}" if project else "uat") + ".bridgelanelabs.com"
    if not port:  # through the shared dev proxy: the live address, ending in .localhost
        return "http://" + (f"{project}." if project else "") + "bridgelanelabs.localhost"
    return "http://" + (f"{project}." if project else "") + f"localhost:{port}"


def _for(env: str, port: str, page: str) -> str:
    """The page with our own links pointing at this environment, plus its banner."""
    if env == "prod":
        return page

    def swap(m: re.Match) -> str:
        host = m.group(1)
        if host in PROJECT_OF:
            project = PROJECT_OF[host]
        elif host.endswith(".bridgelanelabs.com"):
            project = host.removesuffix(".bridgelanelabs.com")
        else:
            return m.group(0)  # someone else's site (Discord, GitHub, ...)
        return 'href="' + _address(env, project, port)

    page = _LINK.sub(swap, page)
    return page.replace("<body>", "<body>\n" + BANNERS[env], 1)


def _html(page: str) -> HTMLResponse:
    return HTMLResponse(page, headers={"Cache-Control": "no-cache"})


@app.middleware("http")
async def pages(request: Request, call_next):
    path = request.url.path
    if path == "/health" or path.startswith("/assets/"):
        return await call_next(request)
    env, project, port = _where(request)
    if project in LANE_PAGES and path in ("/", "/index.html"):
        return _html(_for(env, port, LANE_PAGES[project]))
    lane = PLACEHOLDERS.get(project)
    if lane:
        name, about = lane
        page = COMING_SOON.replace("{{name}}", name).replace("{{about}}", about)
        return _html(_for(env, port, page))
    if path in ("/", "/index.html"):
        return _html(_for(env, port, HOME))
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    """Used by Docker, the server and the deploy pipeline to confirm the app is up."""
    return {"status": "ok"}


# Everything else is the static site (assets/).
app.mount("/", StaticFiles(directory=SITE_DIR, html=True), name="site")
