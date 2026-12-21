# Smarter Extension: Address

[![Test Status](https://github.com/smarter-sh/smarter-extension-address/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/smarter-sh/smarter-extension-address/actions/workflows/test.yml)
[![Lint Status](https://github.com/smarter-sh/smarter-extension-address/actions/workflows/lint.yml/badge.svg?branch=main)](https://github.com/smarter-sh/smarter-extension-address/actions/workflows/lint.yml)
[![Coverage](https://img.shields.io/codecov/c/github/smarter-sh/smarter-extension-address/main?label=coverage&logo=codecov)](https://codecov.io/gh/smarter-sh/smarter-extension-address)
[![Latest Release](https://img.shields.io/github/v/release/smarter-sh/smarter-extension-address?label=release)](https://github.com/smarter-sh/smarter-extension-address/releases)
[![Smarter Extension](https://img.shields.io/badge/Smarter%20Extension-community-0b6e4f)](https://github.com/smarter-sh/extensions-registry)
[![Docs](https://img.shields.io/badge/Read%20the%20Docs-smarter.sh-blue?logo=readthedocs)](https://docs.smarter.sh/en/latest/smarter-framework/smarter-extensions.html)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](LICENSE)

A [Smarter Extension](https://docs.smarter.sh/en/latest/smarter-framework/smarter-extensions.html)
that checks postal addresses with Google's
[Address Validation API](https://developers.google.com/maps/documentation/address-validation), so
that an order is never shipped to an address that doesn't exist. Its tool, `check_address`, speaks
the protocol of a Smarter Interview field's `validator.tool`: it accepts an address that Google
found, as Google standardized it, refuses one that lacks a part or that Google couldn't confirm,
and offers Google's correction of a misspelled one as a suggestion.

## Install

In the Django admin console of a Smarter platform, go to **LLMTool › Extensions › Browse
extensions**, and install **Address**. Configure its `google_maps_api_key` setting, a Google Maps
Platform API key with the Address Validation API enabled, enable it, and list it in an
LLMClient's manifest:

```yaml
spec:
  extensions:
    - address
```

Then name the tool in the Interview field that asks for the address:

```yaml
- name: ship_to
  type: field
  format: address
  prompt: Where should we ship it?
  validator:
    tool: check_address
```

## Develop

An extension runs inside a Smarter platform, so its tests run against Smarter's code, in the
`smarter-api` container of a [Smarter development environment](https://github.com/smarter-sh/smarter)
cloned beside this repository (its `make init`, then `make run`).

```console
make init        # a virtual environment, and the pre-commit hooks
make test        # the tests, with coverage, in the smarter-api container
make validate    # the tests, then the checks that the installer and the registry make
make lint        # every pre-commit hook, on every file
make package     # dist/address-<version>.zip, as a release builds it
```

- `pyproject.toml`: `[project]` and `[tool.smarter]`, with the slug, the tools and the settings
- `address/__init__.py`: the documentation that administrators read, in reStructuredText
- `address/tools.py`: the `check_address` tool
- `address/models.py`: the tool's arguments and result
- `address/services.py`: the call to Google's Address Validation API
- `tests/`: unittest tests, run against Smarter
- `scripts/`: the test runner, and the release's version and archive scripts
- `skills/`, `CLAUDE.md`: instructions for AI coding agents

Start with the [developer guide](https://docs.smarter.sh/en/latest/smarter-framework/extensions/developer-guide.html),
and the official extensions, e.g.
[smarter-extension-weather](https://github.com/smarter-sh/smarter-extension-weather). The rules
that matter most:

- Import only the standard library, Smarter, and the libraries that the platform already installs,
  and declare them in `dependencies`. An extension can't install libraries.
- Use relative imports inside `address/`.
- Write the tool's docstring and its arguments' descriptions for the LLM, which reads them.
- Mock every third-party service in the tests.
- The slug, `address`, is permanent.

## Release

Releases are made by [semantic-release](https://semantic-release.gitbook.io/), on each push to
`main`, from the commits' [conventional commit](https://www.conventionalcommits.org/) types: a
`fix:` or `perf:` releases a patch, a `feat:` a minor version, and a `BREAKING CHANGE:` a major
version. Don't edit `version` in `pyproject.toml` or `CHANGELOG.md` by hand: the release sets the
version, adds its notes to the changelog, tags the commit `v<version>`, and attaches the archive
and its sha256 to the GitHub release. See `release.config.js`.

Before the first release:

- In the repository's **Settings › Actions › General**, give workflows **Read and write
  permissions**: the release pushes its commit and tag.
- The first release is 1.0.0. To start at 0.1.0 instead, tag the first commit `v0.0.0` and push
  the tag before the first `feat:`.
- Add the `CODECOV_TOKEN` secret, for the coverage badge.

Then publish each release in the
[Smarter Extension registry](https://github.com/smarter-sh/extensions-registry), with a pull
request that adds `extensions/address/<version>.yaml`. The release
workflow's summary prints its `archive_url` and `sha256`. The first time, add yourself to its
`publishers.yaml` as `smarter-sh`, with `badge: community`.

## License

AGPL-3.0. See [LICENSE](LICENSE).
