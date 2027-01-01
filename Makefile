# One command: `make all` rebuilds every table and chart from the committed
# cache and runs the tests. No key and no network are needed for that.
# `make refresh` pulls everything again from the Department of Labor portal and
# from BLS; it needs the key and takes about two hours at the portal's rate limit.
# `make verify` runs `make all` and then fails if any output differs from the
# committed list of hashes (docs/output_hashes.csv). It needs no git: tables and
# cached files are compared byte for byte, charts pixel for pixel. A chart that
# differs is reported with the number of differing pixels and the largest difference.
# `make hashes` rewrites that list; run it only after a change meant to alter an output.
#
# The API key is read from the environment only. If a local .env file exists
# (DOL_API_KEY=...), make passes it through; it is never written anywhere.
-include .env
export DOL_API_KEY

# Python 3.12. Override with `make all PYTHON=/path/to/python3.12` if it is not on the PATH.
PYTHON ?= python3.12
PY := .venv/bin/python
REFRESH :=
# The stamp file records that the pinned requirements are installed.
VENV := .venv/.installed

.PHONY: all refresh verify hashes stage0 stage1 stage2 stage3 stage4 stage5 stage6 stage7 sql figures test

all: stage0 stage1 stage2 stage3 stage4 stage5 stage6 stage7 sql figures test

refresh:
	$(MAKE) all REFRESH=--refresh

# Keep a copy of the charts as committed, rebuild, compare. The copy lets a chart
# that differs be measured (how many pixels, by how much, where); it is under
# .verify/, which is not an output and is not in git.
verify: $(VENV)
	$(PY) scripts/verify_outputs.py --keep-charts
	$(MAKE) all
	$(PY) scripts/verify_outputs.py

hashes: $(VENV)
	$(PY) scripts/verify_outputs.py --write

$(VENV): requirements.txt
	@$(PYTHON) -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else "this project is pinned to Python 3.12; found " + sys.version.split()[0])'
	$(PYTHON) -m venv .venv
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -r requirements.txt
	touch $(VENV)

stage0: $(VENV)
	$(PY) scripts/stage0_sources.py $(REFRESH)

stage1: $(VENV)
	$(PY) scripts/stage1_scope.py $(REFRESH)

stage2: $(VENV)
	$(PY) scripts/stage2_pull.py $(REFRESH)

# Stage 3 reads the stage 2 cache. A miss stops the build here. The residual
# check runs only after a pass and changes nothing in the reconciliation.
stage3: $(VENV)
	$(PY) scripts/stage3_reconcile.py
	$(PY) scripts/stage3_residual.py $(REFRESH)

stage4: $(VENV)
	$(PY) scripts/stage4_rates.py $(REFRESH)

# Stage 5 and the stage 6 figures read the cache only. The check by type of
# inspection has one small pull of its own and changes nothing in stage 6. The
# sensitivity checks read the cache only and stop if their first row is not the
# stage 6 result. Four of them leave out groups of names, read from a table.
stage5: $(VENV)
	$(PY) scripts/stage5_trend.py

stage6: $(VENV)
	$(PY) scripts/stage6_findings.py
	$(PY) scripts/stage6_by_type.py $(REFRESH)
	$(PY) scripts/stage6_sensitivity.py

# How long the first citation takes. Reads the cache only and changes nothing in stage 6;
# it takes the list of fourteen ways from the sensitivity checks and stops if the first
# way is not its own table by period.
stage7: $(VENV)
	$(PY) scripts/stage7_store_hours.py

# The second route: the SQL in sql/ rebuilds the published tables from the raw files, in
# DuckDB, and the build stops here if one cell differs or a quality check finds a row.
# The page docs/data_model.md is then written from the SQL and its results.
sql: $(VENV)
	$(PY) scripts/run_sql.py
	$(PY) scripts/data_model.py

figures: $(VENV)
	$(PY) scripts/figures.py

test: $(VENV)
	$(PY) -m pytest
