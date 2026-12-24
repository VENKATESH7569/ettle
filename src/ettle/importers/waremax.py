"""WareMax simulation reports to ettle records.

``waremax run --scenario S --output-dir D`` writes ``D/report.json`` (the
``SimulationReport`` of [WareMax](https://github.com/darg-labs/waremax),
``crates/waremax-metrics/src/report.rs``): throughput, cycle times and
utilisation, plus optional ``sla``, ``congestion``, ``battery`` and
``reliability`` sections. It becomes:

* a ``test_run`` at stage ``sim`` (the ``stage`` option overrides it) whose
  ``metrics`` are the report's numbers: the top-level ones under their own
  names (``throughput_per_hour``, ``p95_cycle_time_s``, ...) and each optional
  section's under ``<section>_<field>`` (``sla_miss_rate``,
  ``battery_total_energy_consumed_wh``, ``reliability_fleet_availability``).
  Per-robot, per-station, ranking and heatmap lists are not copied. A section
  the report leaves out gives no metrics; nothing is filled in.
* an ``evidence`` record of type ``sim_report`` pointing at the report, with
  its sha256 when read from a file, supporting the test run.

The report does not name its scenario or seed. Give ``scenario`` (where the
scenario file is kept) and, when ettle reads the file itself (``ettle import``
and the ``waremax`` source type do), the test run also records the scenario's
``seed`` and sha256. ``seed`` overrides it, for a run made with ``waremax run
--seed``. Without either, the seed is not recorded.

A report does not say whether the fleet is good enough. Give ``pass_if``
(conditions on the metrics, in ettle's condition language, e.g.
``{throughput_per_hour: {gte: 50}, sla_miss_rate: {lte: 0.05}}``) and the
result is ``pass`` or ``fail`` with each criterion recorded; without it the
result is ``inconclusive``. Other options: ``id``, ``title``, ``requirements``,
``robot``, ``model``, ``stage``, ``run_on``.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import PurePosixPath
from typing import Any

import yaml

from ettle.errors import EttleError
from ettle.importers.graith import _criteria

REQUIRED = ("duration_s", "events_processed", "orders_completed", "orders_late", "throughput_per_hour",
            "avg_cycle_time_s", "p95_cycle_time_s", "robot_utilization", "station_utilization")
SECTIONS = ("sla", "congestion", "battery", "reliability")


def is_report(payload: Any) -> bool:
    return isinstance(payload, dict) and all(k in payload for k in ("throughput_per_hour", "events_processed",
                                                                      "orders_completed", "p95_cycle_time_s"))


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def metrics(payload: dict[str, Any]) -> dict[str, float]:
    out: dict[str, float] = {k: payload[k] for k in REQUIRED if _num(payload.get(k))}
    for section in SECTIONS:
        sec = payload.get(section)
        if not isinstance(sec, dict):
            continue
        for k, v in sec.items():
            if _num(v):
                out[k if k.startswith(f"{section}_") else f"{section}_{k}"] = v
    return out


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")


def _name(uri: str | None, scenario: str | None) -> str | None:
    """A stable name for the run: the scenario file's stem, else the report's
    folder (``waremax run --output-dir D`` writes ``D/report.json``), else its stem."""
    if scenario:
        return PurePosixPath(str(scenario).replace("\\", "/")).stem
    if uri:
        p = PurePosixPath(str(uri).replace("\\", "/"))
        stem = p.name.removesuffix(".json")
        if stem == "report" and p.parent.name not in ("", "."):
            return p.parent.name
        return stem.removesuffix(".report")
    return None


def convert(payload: Any, options: dict, uri: str | None = None, raw: bytes | None = None) -> list[dict[str, Any]]:
    if not is_report(payload):
        raise EttleError("invalid_args", "not a WareMax simulation report (report.json from waremax run)")
    missing = [k for k in REQUIRED if not _num(payload.get(k))]
    if missing:
        raise EttleError("invalid_args", f"WareMax report is missing {', '.join(missing)}")
    scenario = options.get("scenario")
    scenario_text = options.get("scenario_yaml")
    seed = options.get("seed")
    scenario_sha = None
    if scenario_text is not None:
        scenario_sha = hashlib.sha256(scenario_text.encode("utf-8")).hexdigest()
        try:
            doc = yaml.safe_load(scenario_text)
        except yaml.YAMLError as e:
            raise EttleError("invalid_args", f"WareMax scenario {scenario or ''} is not YAML: {e}") from e
        if seed is None and isinstance(doc, dict) and isinstance(doc.get("seed"), int):
            seed = doc["seed"]
    name = _name(uri, scenario)
    tid = str(options.get("id") or _slug("waremax-" + (name or "run") + (f"-seed{seed}" if seed is not None else "")))
    means = metrics(payload)
    result, criteria = _criteria(options.get("pass_if"), means)
    tr: dict[str, Any] = {
        "title": options.get("title") or f"WareMax run {name or ''}{f' (seed {seed})' if seed is not None else ''}".strip(),
        "stage": options.get("stage", "sim"),
        "environment": f"waremax scenario {scenario}" if scenario else None,
        "run_on": options.get("run_on"),
        "scenario": scenario,
        "scenario_sha256": scenario_sha,
        "seed": seed,
        "simulated_s": payload["duration_s"],
        "metrics": means,
        "sections": [s for s in SECTIONS if isinstance(payload.get(s), dict)],
    }
    if result:
        tr["result"] = result
        tr["criteria"] = criteria
    else:
        tr["result"] = "inconclusive"
        tr["notes"] = "No pass criterion was given (pass_if), so the result is inconclusive."
    reqs = options.get("requirements")
    if reqs:
        tr["requirements"] = reqs if isinstance(reqs, list) else [reqs]
    for k in ("robot", "model"):
        if options.get(k):
            tr[k] = options[k]
    ev_id = f"{tid}-report"
    ev: dict[str, Any] = {
        "type": "sim_report",
        "title": f"WareMax report: {name or 'run'}",
        "uri": uri,
        "supports": [f"test_run:{tid}"],
        "recorded_on": options.get("run_on"),
    }
    if raw is not None:
        ev["sha256"] = hashlib.sha256(raw).hexdigest()
    tr["evidence"] = [uri] if uri else [f"evidence:{ev_id}"]
    clean = lambda d: {k: v for k, v in d.items() if v not in (None, [], {})}  # noqa: E731
    return [
        {"kind": "test_run", "id": tid, "fields": clean(tr)},
        {"kind": "evidence", "id": ev_id, "fields": clean(ev)},
    ]
