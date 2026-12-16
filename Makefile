# EriGate prototype — fresh-clone test flow
.PHONY: setup fixtures test run

setup:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

fixtures:
	.venv/bin/python tests/make_fixtures.py

test: fixtures
	.venv/bin/python -W ignore -m unittest tests.test_rules tests.test_matching
	.venv/bin/python tests/run_e2e.py

run:
	.venv/bin/uvicorn app.main:app --port 8791
