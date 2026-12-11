# parity

| Check | Status |
|-------|--------|
| Pinned (blocking) | [![pinned](https://img.shields.io/github/actions/workflow/status/holidays/parity/parity-pinned.yml?branch=main&event=push&label=pinned)](https://github.com/holidays/parity/actions/workflows/parity-pinned.yml?query=branch%3Amain+event%3Apush) |
| Nightly: latest releases | [![latest](https://img.shields.io/github/actions/workflow/status/holidays/parity/parity-latest.yml?branch=main&event=schedule&label=nightly%20latest)](https://github.com/holidays/parity/actions/workflows/parity-latest.yml?query=event%3Aschedule) |
| Nightly: unreleased main | [![unreleased](https://img.shields.io/github/actions/workflow/status/holidays/parity/parity-main.yml?branch=main&event=schedule&label=nightly%20unreleased)](https://github.com/holidays/parity/actions/workflows/parity-main.yml?query=event%3Aschedule) |

Parity checks between the language implementations of the holidays project.

Every implementation must return the same result for the same call. There is no
scenario where any projects are allowed to differ, so any mismatch reported
here is a bug, never an accepted divergence. No implementation is the
reference: when projects disagree, the difference is reported as a
difference, and which one is wrong is decided case by case. Every difference must be stated in
the results. Nothing is skipped, allowlisted, or explained away silently.

This repo is deliberately separate from the implementations. Its checks never
gate a PR in `holidays`, `go-holidays` or `python-holidays`: a red run here is
a signal to go fix something.

| Implementation | Repo | Pinned version | Tracked branch |
|----------------|------|----------------|----------------|
| Ruby | [holidays/holidays](https://github.com/holidays/holidays) | 11.9.1 (`ruby/Gemfile`) | `main` |
| Go | [holidays/go-holidays](https://github.com/holidays/go-holidays) | v1.3.0 (`go/go.mod`) | `main` |
| Python | [holidays/python-holidays](https://github.com/holidays/python-holidays) | 0.1.0 (`python/requirements.txt`) | `main` |
| Data | [holidays/definitions](https://github.com/holidays/definitions) | v9.4.0 (`definitions/` submodule) | whatever go-holidays pins |

The pinned versions are the ones the blocking `Pinned` job tests. Keep them in
step: `definitions/` must be the commit the pinned go-holidays release pins,
and the gem and holidays-py should be the releases that ship the same
definitions version.
When you bump a pin, update this table too.

## Three checks

The same suite runs three times, against three different reference points that
never move backwards relative to each other: `pinned <= latest release <= main
tip`.

| Check (job name in CI) | Versions | Blocking? |
|-------|----------|-----------|
| `Pinned (blocking): Go, Ruby and Python must agree` | the pins in this repo | Yes. It is a required check on `main`, so a PR cannot merge while it fails. |
| `Latest releases (non-blocking warning): Go, Ruby and Python should agree` | the newest published release of go-holidays, the gem and holidays-py, resolved fresh each run | No. Never make it required. A red run means a release has already shipped that breaks parity: the pin needs bumping, or the new release needs fixing. |
| `Unreleased main branches (non-blocking warning): Go, Ruby and Python should agree` | tip of go-holidays `main`, the gem's `main` and holidays-py `main` | No. Never make it required. A red run is an early warning that unreleased work would break parity before it ever ships. |

Inside each job, Go is compared with Ruby and with Python in two separate
steps, each with its own pass or fail. Each step's name lists the exact
versions it tested (worked out first by `scripts/resolve-versions.sh`). The job
names carry no versions, so the required check keeps the same name when a pin
changes.

## Library pull requests

Each library's pull requests run parity too, so a change to go-holidays, the
holidays gem or python-holidays cannot merge while it breaks parity. Their
`parity.yml` calls this repository's reusable
[`library-pr.yml`](.github/workflows/library-pr.yml), which tests the pull
request's head commit (forks included) against the other two libraries' `main`
branches, with the definitions that pull request pins. Its check,
`parity / Parity (blocking): Go, Ruby and Python must agree`, is required in
each library's repository.

Go and Python compile the definitions in, so a pull request that bumps the
definitions disagrees with the libraries that are not bumped yet. Bump them in
order: merge the first library's bump with an admin bypass while its parity
check is red, then the next library's bump is checked against it, and the last
one goes green. The holidays gem loads the definitions at runtime and follows
whichever version the check uses.

## Running

```
make parity          # the pinned versions (the blocking check)
make parity-latest   # latest published release of each (non-blocking)
make parity-main     # go-holidays main + gem main + holidays-py main (non-blocking)
PARITY_ORACLES=ruby make parity     # compare Go with Ruby only
PARITY_ORACLES=python make parity   # compare Go with Python only
```

`make parity-latest` and `make parity-main` both work in a temporary copy of
the tree, so your `go/go.mod`, `python/requirements.txt`, `python/.venv` and
`definitions/` checkout are left alone. Both need an authenticated `gh`.

**Prerequisites:**
- Go (see `go/go.mod`).
- Ruby with the pinned `holidays` gem installed. The oracle activates
  `ruby/Gemfile` via `bundler/setup`, so run `bundle install` from `ruby/`.
- Python 3 and the Python oracle's environment, built by `make python-env`
  into `python/.venv` with the holidays-py release pinned in
  `python/requirements.txt`. To check an unreleased holidays-py, build it from
  a local checkout instead: `make python-env
  PYTHON_HOLIDAYS_SRC=../python-holidays`.
- The `definitions/` submodule checked out (`git submodule update --init
  definitions`). Without it the gem falls back to its own bundled data and
  regions diverge; `make parity` refuses to run in that state.

`make smoke` runs only the Ruby and Python oracle smoke checks, and `make vet`
vets the Go harness.
