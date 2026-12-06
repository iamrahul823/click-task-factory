"""pytest plugin: write {nodeid: passed|failed|skipped} to $RESULTS_JSON."""

import json
import os

_res = {}


def pytest_runtest_logreport(report):
    prev = _res.get(report.nodeid)
    if report.failed:
        _res[report.nodeid] = "failed"
    elif report.skipped and prev != "failed":
        _res[report.nodeid] = "skipped"
    elif prev is None:
        _res[report.nodeid] = "passed"


def pytest_sessionfinish(session):
    with open(os.environ.get("RESULTS_JSON", "/logs/verifier/results.json"), "w") as f:
        json.dump(_res, f, indent=0, sort_keys=True)
