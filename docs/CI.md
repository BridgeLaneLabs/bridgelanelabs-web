# Tests and CI: what and why

**What.** CI ("continuous integration") is a list of checks GitHub runs by itself
on every pull request and every push to `main`. The recipe is
`.github/workflows/ci.yml`. The result shows as a green tick or a red cross on
the pull request. In GitHub's **Actions** tab it's listed as
**Test, build & ship to UAT**.

**Rebuild UAT by hand.** If a merge didn't start a run by itself, open Actions,
pick **Test, build & ship to UAT**, click **Run workflow** and choose `main`.

**Why.** Our release flow is local, then UAT, then production. CI is the gate
between "it works on my computer" and UAT: only a green `main` builds the `:uat`
image, and only an image that passed UAT gets promoted to production. Nobody has
to remember to run the tests, because GitHub runs them every time, the same way,
on a clean computer. **Red means don't merge.**

## The two stages

1. **`tests`** (about a minute): the Python tests in `tests/`. They talk to the
   app directly, with no Docker and no internet, so they're fast.
2. **`build-and-check`**: builds the Docker image and starts it exactly like
   `docker compose up --build -d`, then checks `/health` and the home page.
   It only runs if stage 1 passed.

On `main` only, a third job publishes the image for UAT.

## What the tests check

| File | What it proves |
| --- | --- |
| `tests/test_app.py` | Each address gets the right page: production is served as written, UAT and local get their banner and links that stay in that environment, and projects without a site (DIY REAL, spadesys.net, cloudco-op.com...) get the coming-soon page. |
| `tests/test_site_links.py` | Every link and image on our own pages in `site/` points at a file that exists. Catches renamed images and moved pages. |

## Run them yourself (before you push)

```
pip install -r requirements-dev.txt
python -m pytest
```

Same on Windows, Mac and Linux. You should see something like `12 passed`.

## Adding a test

1. Open the file in `tests/` that matches what you changed, or make `tests/test_<thing>.py`.
2. Write a function whose name starts with `test_`. Do the thing, then `assert` what should be true.
3. Run `python -m pytest`. Push. CI runs it too.

A good first test: a bug you just fixed. Write the test that would have caught
it, so it can't quietly come back.
