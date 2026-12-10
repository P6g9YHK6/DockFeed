# Security policy

## Supported versions

Only the latest image (`ghcr.io/p6g9yhk6/dockfeed:latest`, or the newest `v*` tag) gets fixes. Pull it before reporting.

## Reporting a vulnerability

Please don't open a public issue. Use **Report a vulnerability** on the [Security tab](https://github.com/P6g9YHK6/DockFeed/security/advisories/new) instead, so it stays private until a fix is out.

Include the image tag, how DockFeed reaches Docker (socket mount or socket proxy) and steps to reproduce. I'll reply within a few days.

## Scope

DockFeed reads the Docker socket, so what matters most is anything that gets around the limits described in [Security](README.md#security):

- Reaching any Engine API endpoint other than the three allowed `GET` calls
- Anything a web client sends reaching Docker, or changing what DockFeed fetches
- Header injection into the feed (self link, `Host`, `X-Forwarded-Proto`)
- Feed content from a forge or a release note breaking out of the Atom/RSS output (XSS in readers)
- Requests to hosts other than the matched forges (SSRF through labels or image names)

Out of scope: what the forges publish in their release notes, and running DockFeed with a socket proxy that allows more than the README says.
