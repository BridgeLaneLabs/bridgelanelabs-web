# Bridge Lane Labs — how a project ships

Every project follows the same path. No step is skipped, and each one has a clear "done when".

| # | Stage | Where | Who looks | Done when |
|---|---|---|---|---|
| 1 | **Build & review locally** | Your PC, Docker | You | `docker compose up --build -d` runs from a fresh clone; the site works at its local address; `/health` returns ok |
| 2 | **Commit & push** | GitHub (BridgeLaneLabs org) | You | Work is on a branch, pushed, with a pull request describing the change |
| 3 | **Review link** (informal) | Test server via Cloudflare quick tunnel | You and the customer | Customer has poked at it; fixes are looped back through steps 1–2 |
| 4 | **UAT** (formal) | Test server, stable URL behind Cloudflare Access login | Customer | Customer signs off that it meets their requirements. The exact build they approved is tagged. |
| 5 | **Production** | Prod server via named Cloudflare Tunnel | Everyone | The approved build (same image, not rebuilt) is live on the real domain; `/health` ok |

## Rules

- **Nothing reaches a server without passing step 1.** If it doesn't run locally from a fresh clone, it doesn't ship.
- **The customer approves a build, not a description.** What passes UAT is exactly what goes to production.
- **Servers have no open web ports.** All traffic arrives through Cloudflare Tunnel.
- **Secrets never go in git.** They live in `.env` files on the machine that needs them.
- **Rollback = redeploy the previous approved image.**

## Servers

| Name | Role | Notes |
|---|---|---|
| `bll-prod-01` | Production | Oracle A1, 1 OCPU / 6 GB, 50 GB boot + 100 GB data disk, Ubuntu 24.04 |
| existing Oracle server | Test / review / UAT | Oracle A1, 1 OCPU / 6 GB, 47 GB boot |

New servers are built with `server/bootstrap.sh`.

**For now, UAT for bridgelanelabs.com runs on `bll-prod-01`, next to production**, in its own folder (`/opt/bll/bridgelanelabs-web-uat/`), with its own tunnel (`bridgelanelabs-web-uat`) and its own compose project and network. It's the same machine and the same image, so UAT matches production exactly. Other projects' UAT can move to the test server later.

## Addresses

| Stage | Address pattern | Example |
|---|---|---|
| Local | `http://localhost:<port>` | http://localhost:8100 |
| Review | random Cloudflare quick-tunnel link | `https://some-words.trycloudflare.com` |
| UAT | `uat-<project>.bridgelanelabs.com`, always under bridgelanelabs.com, even for projects with their own domain (one level only, for the free certificate) | `uat.bridgelanelabs.com` for the main site, `uat-dentlines.bridgelanelabs.com`, `uat-spadesys.bridgelanelabs.com` |
| Production | the real domain or `<project>.bridgelanelabs.com` | `bridgelanelabs.com`, `dentlines.bridgelanelabs.com` |

## Deploy pipeline

Build once, promote the same image. Servers pull updates; nothing pushes into a server.

| When | What happens | Where |
|---|---|---|
| Push a branch / open a PR | GitHub Actions builds the image and checks `/health`. Red = it can't merge. | GitHub |
| Merge to `main` | The image is pushed to GHCR as `ghcr.io/bridgelanelabs/<repo>:sha-<commit>` and tagged `uat` | GitHub → GHCR |
| Every minute | The test server checks for a new `uat` image, pulls it, restarts. UAT address shows it. | Test server |
| Customer signs off | You press **Promote to production** (a manual GitHub Action) for that commit. It retags the same image `prod`; there's no rebuild. | GitHub → GHCR |
| Every minute | The prod server checks for a new `prod` image, pulls it, restarts. | Prod server |
| Something's wrong | Press **Promote to production** on the previous approved commit. | GitHub |

Each project on a server has:

- a folder `/opt/bll/<project>/` holding its compose files and `.env` (`TUNNEL_TOKEN`, and `IMAGE_TAG=uat` or `prod`)
- its own Cloudflare Tunnel container in its compose file, so projects never share a router or a network
- an entry in the server's update timer (set up by `server/bootstrap.sh`)

The same files go in every repo: `.github/workflows/ci.yml`, `.github/workflows/promote.yml`, `compose.prod.yaml`, `.env.example`.

## Cloudflare setup (once per project, per environment)

Names below match Cloudflare's dashboard as of December 2026; it moves things around.

1. **Tunnel:** Networking → Tunnels → Create a Tunnel (Cloudflared), named `<project>-uat` or `<project>-prod`. Pick the **Docker** tile and use the copy button; the token is everything after `--token`. Put it in that server's `.env` with nano, never in git or a chat. **Don't run the install command on your PC**: the connector is the tunnel container on the server. The wizard's **Continue** stays disabled until a connector checks in, so leave the wizard (Networking → Tunnels) and add the route from the tunnel's own page. If a token is ever exposed, use **Refresh token** on the tunnel (or delete and recreate it) and update `.env`.
2. **Route** on that tunnel: Add a route → **Published application**. Use the address from the table above, service `HTTP`, URL `web:8000` (the container's name and port, inside that project's own Docker network, so prod and UAT can both say `web:8000`). Cloudflare creates the public DNS record (a proxied CNAME to `<tunnel-id>.cfargotunnel.com`) itself. Don't add it by hand, and delete any old record with the same name first.
3. **UAT only, add a login:** Zero Trust → Access → Applications → Add → **Self-hosted and private**, then add a destination of type **public hostname** (the UAT address), not a private hostname or IP. "Private" destinations are only for people on Cloudflare's WARP client. The first screen is only a picker with example diagrams: the **Public DNS** tab is our case. Click **Continue with Self-hosted and private**; the name, destination and policy come after. Policy (**Create new policy**): a Policy Name, Action **Allow**, Include → **Emails** → you and the customer, then **Save policy**. Ignore the MFA, justification and RDP connection settings. Then attach the policy to the application and **save the application too**: a saved policy on its own protects nothing. **Login method:** turn on **One-time PIN** (Zero Trust → **Integrations → Identity providers** → Add new identity provider → One-time PIN). New Zero Trust accounts no longer get it automatically. If the application has "accept all available identity providers" on, it shows up on the login page by itself. Otherwise, select it in the application's login methods. Visitors then see **Send login code**. A code is only sent to emails the policy allows, and it expires after 10 minutes. The default "Cloudflare" method means a Cloudflare dashboard account (email + password), which customers won't have. Google, GitHub or Apple can be added too, as long as the addresses they use are in the policy. Check it worked: `curl -sI https://<uat address>` should give a 302 to `*.cloudflareaccess.com`, not a 200.
4. **Image:** the GHCR package must be pullable by the server. Public is fine for public sites (it holds only the built site, no secrets). For client work, keep it private and give the server a read-only token (`docker login ghcr.io`, scope `read:packages`).

The domain must use Cloudflare's DNS. Cloudflare provides HTTPS; servers never get certificates.

**Status, bridgelanelabs.com (2026-12-01):** UAT is live at https://uat.bridgelanelabs.com on `bll-prod-01` (tunnel `bridgelanelabs-web-uat`, published application → `web:8000`). The GHCR package `bridgelanelabs-web` is public. The Access login for UAT isn't set up yet, so UAT is open to anyone for now.

## Standard extras (every project, from day one)

- **Protect `main`:** changes arrive only by pull request, and the CI build must pass.
- **Pin versions:** exact image versions (for example cloudflared), never `latest`.
- **Alerts:** an uptime check on each production address, plus a message when a deploy fails.
- **Backups:** for any project that stores data.

## New repositories

- **Owner:** the BridgeLaneLabs org, never a personal account.
- **Name:** short, lowercase, dashes, product first: `bridgelanelabs-web`, `dentlines-app`, `spadesys-api`.
- **Description:** one line on what it is and what it's built with.
- **Visibility:** public by default; private only while a work in progress.
- **Create it empty:** no README, .gitignore or license from GitHub. The project template supplies them.
- **License:** none by default (readable, not reusable). Add MIT only for code meant to be reused, and exclude brand assets and photos.
