GO ?= go
PYTHON ?= python3

# PYTHON_HOLIDAYS_SRC, when set, makes python-env install holidays-py from that
# local checkout instead of the release pinned in python/requirements.txt, to
# check unreleased Python changes before they ship.
PYTHON_HOLIDAYS_SRC ?=

.PHONY: parity parity-main parity-latest vet smoke python-env

# parity runs the comparison suite (curated corpus plus the exhaustive
# 1970-2050 sweep) of Go against the Ruby oracle and the Python oracle.
# Requires Ruby with the gem pinned in ruby/Gemfile installed (`bundle
# install` from ruby/), the Python oracle's environment (`make python-env`),
# plus the `definitions/` submodule checked out: the Ruby oracle loads our
# region YAML into the gem via load_custom.
# -count=1 is required: go test caches a passing result keyed only on Go inputs,
# but this suite's outcome also depends on the gem, its pin, and definitions/,
# which the cache cannot see, so a cached run can report a stale green.
# PARITY_ORACLES picks which oracles Go is compared against: ruby, python, or
# a comma-separated list. Unset compares against all of them. CI runs Ruby and
# Python as separate steps so each shows its own result.
# See README.md for prerequisites.
parity:
	@ls definitions/*.yaml >/dev/null 2>&1 || { \
		echo "error: definitions/ submodule is empty; the oracle would load no region YAML and every region would mismatch." >&2; \
		echo "Run: git submodule update --init definitions" >&2; \
		exit 1; \
	}
	@case ",$$(echo "$${PARITY_ORACLES:-python}" | tr 'A-Z' 'a-z' | tr -d ' ')," in *,python,*) \
		"$${PARITY_PYTHON:-python/.venv/bin/python}" -c "import holidays_py" 2>/dev/null || { \
			echo "error: the Python oracle's environment cannot import holidays_py, so the Python oracle cannot start." >&2; \
			echo "Run: make python-env" >&2; \
			exit 1; \
		};; \
	esac
	cd go && $(GO) test -count=1 -v -timeout=20m ./...

# python-env builds python/.venv, the environment python/oracle.py runs under,
# with holidays-py pinned by python/requirements.txt (or PYTHON_HOLIDAYS_SRC).
# It uses uv when it is installed, and otherwise the standard library's venv
# and pip (which on Debian-based systems needs the python3-venv package).
python-env:
	@if [ -n "$(PYTHON_HOLIDAYS_SRC)" ]; then \
		echo "installing holidays-py from $(PYTHON_HOLIDAYS_SRC)"; \
		set -- "$(PYTHON_HOLIDAYS_SRC)"; \
	else \
		set -- -r python/requirements.txt; \
	fi; \
	if command -v uv >/dev/null 2>&1; then \
		uv venv --quiet --allow-existing --python "$(PYTHON)" python/.venv && \
		uv pip install --quiet --python python/.venv/bin/python "$$@"; \
	else \
		$(PYTHON) -m venv python/.venv && \
		python/.venv/bin/pip install --quiet --upgrade pip && \
		python/.venv/bin/pip install --quiet "$$@"; \
	fi

# parity-main runs the same suite against go-holidays main, the gem's main and
# holidays-py main (the non-blocking check). scripts/use-main.sh rewrites
# go.mod, python/requirements.txt (rebuilding python/.venv) and the definitions
# checkout, so this works in a temporary copy of the tree and leaves
# yours untouched. Needs an authenticated gh (in Actions, GH_TOKEN).
parity-main:
	@work="$$(mktemp -d)" && trap 'rm -rf "$$work"' EXIT && \
		cp -a . "$$work/parity" && cd "$$work/parity" && rm -rf python/.venv && \
		scripts/use-main.sh && \
		BUNDLE_GEMFILE="$$PWD/ruby/Gemfile.main" $(MAKE) parity

# parity-latest runs the same suite against the latest published release of
# each implementation (not main tip, and not whatever this repo currently
# pins). scripts/use-latest-release.sh does the rewriting, so this works in a
# temporary copy of the tree and leaves yours untouched. Needs an
# authenticated gh (in Actions, GH_TOKEN).
parity-latest:
	@work="$$(mktemp -d)" && trap 'rm -rf "$$work"' EXIT && \
		cp -a . "$$work/parity" && cd "$$work/parity" && rm -rf python/.venv && \
		scripts/use-latest-release.sh && \
		BUNDLE_GEMFILE="$$PWD/ruby/Gemfile.latest" $(MAKE) parity

vet:
	cd go && $(GO) vet ./...

# smoke drives each oracle directly over its NDJSON contract.
smoke:
	ruby/oracle_smoke.sh
	python/oracle_smoke.sh
