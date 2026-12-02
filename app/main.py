"""Bridge Lane Labs web: serves the lanes landing page plus a health check.

Addresses of projects that aren't built yet (for example diyreal.bridgelanelabs.com)
can point at this same site; they get a "coming soon" page instead of the home page.
"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

SITE_DIR = Path(__file__).resolve().parent.parent / "site"
COMING_SOON = (Path(__file__).resolve().parent / "coming_soon.html").read_text(encoding="utf-8")

# Hostname -> (project name, one line about it).
# Remove a line here once that project has its own site and tunnel.
_SOON = "Getting its own home here soon."
PLACEHOLDERS = {
    "diyreal.bridgelanelabs.com": ("DIY REAL", "Do-it-yourself hosted, real websites."),
    "dentlines.bridgelanelabs.com": ("Dent Lines", _SOON),
    "rantface.bridgelanelabs.com": ("Rant Face", _SOON),
    "spadesys.bridgelanelabs.com": ("Spadesys", _SOON),
    "spadesys.net": ("Spadesys", _SOON),
    "www.spadesys.net": ("Spadesys", _SOON),
    "cloudcoop.bridgelanelabs.com": ("Cloud Co-op", _SOON),
    "cloudco-op.com": ("Cloud Co-op", _SOON),
    "www.cloudco-op.com": ("Cloud Co-op", _SOON),
}
# Each one's UAT address (uat-<project>.bridgelanelabs.com) shows the same page.
PLACEHOLDERS.update({
    f"uat-{host.split('.')[0]}.bridgelanelabs.com": page
    for host, page in list(PLACEHOLDERS.items())
    if host.endswith(".bridgelanelabs.com")
})

app = FastAPI(title="Bridge Lane Labs", docs_url=None, redoc_url=None, openapi_url=None)


def _lane(request: Request) -> tuple[str, str] | None:
    """The placeholder for this request's hostname, if it's an unbuilt lane."""
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    host = host.split(",")[0].strip().split(":")[0].lower().rstrip(".")
    return PLACEHOLDERS.get(host)


@app.middleware("http")
async def coming_soon(request: Request, call_next):
    lane = _lane(request)
    path = request.url.path
    if lane and path != "/health" and not path.startswith("/assets/"):
        name, about = lane
        page = COMING_SOON.replace("{{name}}", name).replace("{{about}}", about)
        return HTMLResponse(page, headers={"Cache-Control": "no-cache"})
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    """Used by Docker, the server and the deploy pipeline to confirm the app is up."""
    return {"status": "ok"}


# Everything else is the static site (index.html, assets/).
app.mount("/", StaticFiles(directory=SITE_DIR, html=True), name="site")
