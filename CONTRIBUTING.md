# Contributing

Bug reports, ideas and pull requests are welcome. For anything bigger than a small fix, open an issue first so we can agree on the approach.

If an image isn't matched to its repo, open an issue with the image name and the repo it should map to. Most of the time the right fix is a rule in `dockfeed/source.py` or an entry in `OFFICIAL_IMAGES` there, which helps everyone running it.

## Running it

See [Development](README.md#development): a virtualenv, `python -m dockfeed --once` for one scan, `python -m dockfeed` to serve on :8080. `DOCKER_HOST` can point at a remote engine.

## Before opening a pull request

```sh
pytest --cov                                     # must pass, fails under 80% coverage
ruff check . && ruff format --check . && mypy dockfeed
```

CI also runs pip-audit, hadolint, actionlint and the tests on Python 3.12 and 3.14. `pre-commit install` runs the ruff checks on every commit.

- A new dependency goes in `requirements.txt`, then regenerate `requirements.lock` (command in the README)
- A new import that fails only in the image was pruned by `docker/slim.sh`: take it out of the `rm` lists there
- A new entry in `OFFICIAL_IMAGES` should point at the upstream project, not at the Docker library repo

## Releases

Every push to `main` publishes `latest` to GHCR. A `v*.*.*` tag publishes that version too.

## Style

- Match the surrounding code; ruff and mypy in strict mode cover the basics
- Keep pull requests focused on one thing
- Contributions are under the [MPL-2.0](LICENSE), same as the rest of the project
