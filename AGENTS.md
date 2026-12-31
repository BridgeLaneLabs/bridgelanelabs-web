# bridgelanelabs-web — notes for AI agents

The bridgelanelabs.com home page. Owner: Derek Augustine (Bridge Lane Labs, Pittsburgh).
These rules are for every AI agent working here (Claude, Gemini, Copilot, Codex, Cursor and others). This file is the master; `CLAUDE.md` and `GEMINI.md` just import it.
Read `README.md` for what it is and `docs/WORKFLOW.md` for how every Bridge Lane Labs project ships (it points to the handbook; on Derek's PC read `D:\dev\handbook\workflow\`). Follow the workflow; don't skip stages.

**Trust the code over the docs; keep README's Status true.** If README says something works, check the code before you build on it. When you add or finish a feature, move it from *Planned* to *What works today*.

## How Derek wants to work
- Derek follows along in VS Code and approves changes. **Explain what you're about to do before doing it**, in plain words.
- Small steps. One change, show it, then the next.
- **Never commit or push without asking first.** Show `git status` / the diff, then wait for a yes.
- Work on a branch and open a pull request; don't commit straight to `main` once the repo has history.
- If something is unclear, ask. Don't guess at business decisions (pricing, names, what a project is).

## Run and check
- Normal:  `docker compose up --build -d`  → http://localhost:8100 , `/health` → `{"status":"ok"}`
- Review mode (live edits + shareable link): `./review.sh` (on Windows use the compose command inside it)
- Tests: `pip install -r requirements-dev.txt` once, then `python -m pytest` (what and why: `docs/CI.md`). Add or update a test with each change.
- A change is "done" only when it runs from a fresh clone.

## Rules
- Ports: only `127.0.0.1:<port>`, never `0.0.0.0`. This project's port is its row in the handbook's port list; don't pick another.
- No secrets in git. `.env` files stay local.
- Don't edit or delete anything in `archive/` (old versions kept on purpose; it's git-ignored).
- Keep the look: the Bridge Lane Labs green screen (handbook `brand/README.md`), with Zuppy's black-and-white night photo left as it is, the green skyline logo, and the lanes. `site/assets/bll-theme.css` is an exact copy of the handbook's `brand/theme.css`: change it there first, then copy it here and raise the `?v=` number in the pages. Dent Lines keeps its own Gulf colours. Photo credit to Richard "Zuppy" Zupsic stays in the footer.
- Servers have no open web ports; traffic comes through Cloudflare Tunnel.
- Server setup lives in `server/bootstrap.sh`. Change the script, not the server by hand.

## Layout
- `site/` the page (`index.html`, `assets/`)
- `app/main.py` FastAPI app serving `site/` + `/health`
- `compose.yaml`, `compose.review.yaml`, `review.sh`, `Dockerfile`
- `docs/WORKFLOW.md` the shipping process; `server/` server setup; `brand/` logos
