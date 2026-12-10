<p align="center"><img src="assets/icon.svg" width="128" alt="DockFeed icon"></p>

# DockFeed

[![Lint and test](https://github.com/P6g9YHK6/DockFeed/actions/workflows/test.yml/badge.svg)](https://github.com/P6g9YHK6/DockFeed/actions/workflows/test.yml)
[![Publish Docker image](https://github.com/P6g9YHK6/DockFeed/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/P6g9YHK6/DockFeed/actions/workflows/docker-publish.yml)
[![License: MPL 2.0](https://img.shields.io/badge/license-MPL%202.0-blue.svg)](LICENSE)

One Atom/RSS feed with the release notes of everything running on your Docker host.

DockFeed reads the Docker socket, works out which source repository each container comes from, and merges their release feeds into a single Atom feed you can subscribe to in any RSS reader.

Complementary to Watchtower (auto-updates) and Diun (notifications), DockFeed gives you the full release notes in one place so you stay informed on your terms.

No database, no required API tokens, no config file. Plain Python with a single dependency (feedparser), shipped as a 24 MB `scratch` image (about 9 MB to download) for amd64, arm64 and armv7.

<p align="center"><img width="686" height="480" alt="demo" src="https://github.com/user-attachments/assets/f1ae9975-c82a-4292-ba45-d7e719a950b6" /></p>

## Quick start

```yaml
services:
  dockfeed:
    image: ghcr.io/p6g9yhk6/dockfeed:latest
    container_name: dockfeed
    restart: unless-stopped
    ports:
      - 8080:8080
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

Then subscribe to `http://<host>:8080/feed.atom` in your RSS/Atom reader. The first scan takes a few seconds; `/status` shows what was found.

See [Security](#security) for what limits DockFeed's calls, and for a setup behind a socket proxy.

### Unraid (Community Applications)

DockFeed is available in [Community Applications](https://unraid.net/community/apps) (search "DockFeed").

The template drops all capabilities and runs with a read-only filesystem, and DockFeed itself only ever makes three read-only calls to the Docker API (see [Security](#security)). It's a zero-config install that fits right alongside Watchtower or Diun on your Unraid server.

### Image tags

| Tag | Built from |
| --- | --- |
| `latest` | Every push to `main` |
| `1.2.3`, `1.2` | Release tags `v1.2.3` |
| `sha-abc1234` | A specific commit |

## Endpoints

| Path | What |
| --- | --- |
| `/feed.atom` (or `/`) | The merged Atom feed, newest first |
| `/feed.atom?container=sonarr,radarr` | Only these containers |
| `/feed.atom?kind=release` | Drop the commit fallbacks; `kind=commit` for the opposite |
| `/status` | JSON: every repo, how it was resolved, errors, and which containers couldn't be resolved |
| `/healthz` | Liveness |

Any RSS or Atom reader can subscribe to it.

Each entry is titled `<container>: <release>` (or `<container> (commit): <message>`), keeps the original release notes, and ends with a line linking the repo, the containers using it and the host they run on, and the version currently running when the image says so, e.g. `github.com/DIYgod/RSSHub · used by rsshub on Tower · running 2026-10-31`. Containers are also set as Atom categories, so readers that filter on tags can use them.

## How a container is matched to a repo

First match wins:

1. `dockfeed.source` label on the container
2. `org.opencontainers.image.source` or `org.label-schema.vcs-url` image label (most images built with GitHub Actions have one)
3. `org.opencontainers.image.url` when it points at a known forge
4. The image name: `ghcr.io/owner/repo`, `codeberg.org/...`, `registry.gitlab.com/...`, linuxserver.io images (`lscr.io/linuxserver/x` maps to `linuxserver/docker-x`), and a built-in list of popular Docker Hub official images (`redis`, `postgres`, `nginx`, ...)

If none of that works, DockFeed looks the image up (disable with `DISCOVER=false`):

5. A forge next to the registry: `dock.mau.dev/mautrix/signal` is found at `mau.dev/mautrix/signal` (GitLab, Gitea and Forgejo are detected through their API)
6. For Docker Hub `owner/name` images, `github.com/owner/name` then `github.com/owner/docker-name`
7. Repo links in the image's Docker Hub description, preferring a link whose name matches the image, then one whose owner matches the namespace, then the most starred. Packaging repos like `docker-library/*` are ignored
8. A GitHub search, keeping only a repo whose owner matches the Docker Hub namespace and whose name matches the image (`umap/umap` finds `umap-project/umap`, `portainer/portainer-ee` finds `portainer/portainer`, never an unrelated repo that happens to share the name)

Every candidate is checked to exist before it's used. Results are cached: a match for the life of the process, a miss for 24 hours. Rate limits or network errors aren't cached, so the lookup is retried on the next scan. `/status` shows which step matched each repo.

Containers sharing a repo (an app plus its worker, for example) are merged into one set of entries. Anything left over, typically closed-source images, is listed under `unresolved` in `/status`. Add a `dockfeed.source` label to point it somewhere, or `dockfeed.enable=false` to silence it.

## Releases or commits

In the default `auto` mode, DockFeed uses the repo's releases, and switches to commits when:

- the repo has no releases and no tags, or
- the newest release is older than `STALE_RELEASE_AFTER` (one year by default)

GitHub and GitLab list tags in place of releases when a repo only tags, so tag-only projects are still treated as releasing.

Commit entries are titled with the commit's first line and show the full message, line breaks included, whatever forge it comes from.

Supported forges: GitHub, GitLab (gitlab.com and self-hosted), Gitea, Forgejo and Codeberg. Self-hosted instances are detected through their API.

## Summaries

A busy container can fill your reader with updates all day. In summary mode DockFeed holds a container's updates back, and at each cutoff publishes one entry per container for what came out since the last one, titled like `sonarr (summary): 3 new releases, latest v4.2`, with the full notes of each update inside. All containers in summary mode go out together. Containers in direct mode aren't held back.

Set `FEED_TYPE=summary` for every container, or `dockfeed.feed=summary` on the ones you want. `dockfeed.feed=direct` does the opposite when `FEED_TYPE=summary`. Containers sharing a repo share one summary, and a label on any of them applies to all of them.

`SUMMARY_CUTOFF` and `SUMMARY_PERIOD` set the schedule for all of them; there's no label for it. The default is every day at midnight. `SUMMARY_CUTOFF` is in the time zone set by `TZ`, or UTC without one, and stays at that time of day when daylight saving changes (so that day's window is an hour shorter or longer). Shorter periods line up on it too, so `6h` with `07:00` means 01:00, 07:00, 13:00 and 19:00. Longer periods count from 1 Jan 1970, so `48h` fires every second day and `7d` always lands on a Thursday. A summary shows up on the first scan after the cutoff, so up to one `REFRESH_INTERVAL` late.

- No updates means no entry.
- The feed shows the summaries of the last `ITEMS_PER_REPO` periods.

DockFeed stores nothing for this. Each scan works the summaries out from the current time and the dates in the repo's feed, so restarts don't lose anything and no volume is needed. That has some limits:

- A summary can only include what the forge's feed still lists, which is its most recent entries. A very busy repo can lose older updates from a summary.
- Updates go by their date. A commit dated before the last cutoff (a branch merged days after it was written, say) lands in a summary that's already out, so readers that have seen it won't show it.
- A release whose date changes when edited moves to a later summary, so it can appear twice.
- Entries with no date never appear.

`/status` shows each repo's `feed` type, how many updates are `held`, and when the next summary goes out (`next_summary`).

## Container labels

| Label | Effect |
| --- | --- |
| `dockfeed.enable=false` | Leave this container out |
| `dockfeed.source=https://github.com/owner/repo` | Override the detected repo |
| `dockfeed.mode=releases` | `auto` (default), `releases` or `commits` |
| `dockfeed.branch=dev` | Branch to follow in commit mode, defaults to the repo's default branch. Handy for images that track `main` or `dev` |
| `dockfeed.feed=summary` | `direct` or `summary`, overrides `FEED_TYPE`. See [Summaries](#summaries) |
| `dockfeed.include=^v\d` | Only keep entries whose title matches this regex |
| `dockfeed.exclude=(?i)rc\|beta` | Drop entries whose title matches, overrides the global `EXCLUDE` |

Filters run before the staleness check, so a project that only ships filtered-out prereleases falls back to commits.

## Environment

| Variable | Default | |
| --- | --- | --- |
| `DOCKER_HOST` | `unix:///var/run/docker.sock` | `tcp://socket-proxy:2375` works too |
| `LISTEN_ADDR` | `:8080` | |
| `REFRESH_INTERVAL` | `1h` | `90s`, `30m`, `1h30m`, `1d`... |
| `STALE_RELEASE_AFTER` | `365d` | `0` never falls back on age |
| `ITEMS_PER_REPO` | `10` | Entries kept per repo, or summaries kept per repo in summary mode |
| `MAX_ITEMS` | `500` | Cap on the merged feed, applied after `?container=` filtering |
| `CONCURRENCY` | `8` | Parallel forge requests |
| `FEED_TYPE` | `direct` | `summary` publishes one entry per period instead of every update. See [Summaries](#summaries) |
| `SUMMARY_PERIOD` | `24h` | Time between summaries |
| `SUMMARY_CUTOFF` | `00:00` | Time of day (`HH:MM`) that summaries close and go out |
| `TZ` | `UTC` | Time zone name for `SUMMARY_CUTOFF`, summary dates and logs, e.g. `Europe/Zurich`. An unknown name logs a warning and uses UTC |
| `EXCLUDE` | | Regex on titles applied to every repo, e.g. `(?i)-rc\|beta\|alpha\|nightly` |
| `INCLUDE_STOPPED` | `false` | Also follow stopped containers |
| `LOG_LEVEL` | `INFO` | `DEBUG` also logs every HTTP request |
| `DISCOVER` | `true` | Enables lookup steps 5 to 8 of [repo matching](#how-a-container-is-matched-to-a-repo) |
| `GITHUB_TOKEN` | | Optional, any token with no scopes. Raises the GitHub API limit used by steps 7 and 8 from 60 to 5000 requests an hour |
| `HOST_NAME` | the Docker host's name | Shown in each entry as "used by x on HOST_NAME". Read from the engine (`/info`) by default, since inside a container `$HOSTNAME` is the container ID |
| `FEED_TITLE` | `DockFeed` | |
| `PUBLIC_URL` | | Base URL for the feed's self link when behind a proxy |

## Security

DockFeed makes exactly three calls to the Engine API, all `GET`: `/containers/json`, `/images/<digest>/json` and `/info`. The Docker client checks every request against that list before it touches the socket and refuses anything else, so no other endpoint (create, exec, delete, logs...) can be reached through DockFeed's code.

The web server only hands out pages: `GET` and `HEAD` are the only methods it accepts (anything else gets a 405), requests with a body get a 400, URLs over 2 KB get a 414, idle connections time out after 15 seconds and at most 64 are served at once. The `Host` and `X-Forwarded-Proto` headers only make it into the feed's self link when they look like a real host and `http`/`https`. Nothing a client sends is ever passed to Docker.

The allowlist above is what limits the calls. If you want that enforced outside DockFeed too, point `DOCKER_HOST` at a socket proxy that only allows `CONTAINERS`, `IMAGES` and `INFO` (leave `INFO` off and set `HOST_NAME` instead if you prefer), and drop the socket mount from DockFeed. The proxy sits on an internal network shared only with DockFeed, and publishes no ports. This is also in [`compose.socket-proxy.example.yaml`](compose.socket-proxy.example.yaml):

```yaml
services:
  socket-proxy:
    image: lscr.io/linuxserver/socket-proxy:latest
    container_name: socket-proxy
    restart: unless-stopped
    environment:
      CONTAINERS: 1
      IMAGES: 1
      INFO: 1
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    read_only: true
    tmpfs:
      - /run
    networks:
      - docker-api

  dockfeed:
    image: ghcr.io/p6g9yhk6/dockfeed:latest
    container_name: dockfeed
    restart: unless-stopped
    depends_on:
      - socket-proxy
    ports:
      - 8080:8080
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    environment:
      DOCKER_HOST: tcp://socket-proxy:2375
    networks:
      - docker-api
      - default

networks:
  docker-api:
    internal: true
```

On Unraid, set the template's Docker Host (under advanced) to the proxy and remove the Docker Socket path.

The feed lists everything you run and at which versions, so don't expose it publicly without auth.

Release and commit feeds are fetched without credentials, with conditional requests so an unchanged feed costs a 304.

## Development

Needs Python 3.12 or newer.

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m dockfeed --once > feed.atom   # one scan, print the feed, exit
python -m dockfeed                      # serve on :8080
pytest --cov                            # tests, fails under 80% coverage
ruff check . && ruff format --check . && mypy dockfeed
```

`DOCKER_HOST` can point at a remote engine for testing, for example through an SSH-forwarded socket:

```sh
ssh -NL /tmp/remote.sock:/var/run/docker.sock myserver &
DOCKER_HOST=unix:///tmp/remote.sock python -m dockfeed --once
```

The code is split by concern, all under `dockfeed/`: `docker.py` (socket client), `source.py` (label and image name rules), `discover.py` (network lookups for unlabeled images), `forge.py` (GitHub, GitLab, Gitea and Forgejo feeds), `feed.py` (Atom and RSS in, Atom out), `summary.py` (folding updates into digests) and `app.py` (config, scan loop, HTTP). Apart from feedparser, everything is standard library.

The image is built from `python:3.14-alpine`, then `docker/slim.sh` copies only what DockFeed needs onto `scratch`: the interpreter, the stdlib minus tests, GUI, REPL, database and other unused modules (as bytecode only), the shared libraries those link against, the time zone database and the CA bundle. A smoke stage (`docker/smoke.py`) runs inside that filesystem during the build, so pruning too much fails the build rather than the container. If a new import fails in the image only, the module was pruned: take it out of the `rm` lists in `slim.sh`. Tracebacks in the image show no source lines, since only bytecode ships.

`requirements.lock` is the hash-pinned resolution of `requirements.txt` that the image installs. After changing `requirements.txt`, regenerate it with:

```sh
uv pip compile requirements.txt -o requirements.lock --python-version 3.14 --generate-hashes
```

### CI

- **Lint and test** runs on every push and pull request: ruff (lint and format), mypy in strict mode, pip-audit on the locked dependencies, hadolint on the Dockerfile, actionlint on the workflows, pytest on Python 3.12 and 3.14, and a check that `requirements.lock` still matches `requirements.txt`. `.pre-commit-config.yaml` runs the same ruff checks locally (`pip install pre-commit && pre-commit install`).
- **Publish Docker image** builds the multi-arch image and pushes it to GHCR on every push to `main` and on `v*.*.*` tags.
- **Official images** checks every week that each repo in the official image map (`OFFICIAL_IMAGES` in `dockfeed/source.py`) still exists, kept its name and is not archived, and fails with the list of entries to fix.
- Dependabot opens weekly grouped PRs for the Python dependencies, the base image and the actions. They're merged automatically once lint and tests pass; for Python bumps the lock file is regenerated first.

To cut a release: `git tag v1.0.0 && git push --tags`.

### Contributing

Issues and pull requests are welcome. If an image isn't matched to its repo, open an issue with the image name and the repo it should map to. Most of the time the right fix is a rule in `dockfeed/source.py` or an entry in the official image list, which helps everyone running it.

See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request, and [SECURITY.md](SECURITY.md) to report a vulnerability privately.

## License

[Mozilla Public License 2.0](LICENSE)
