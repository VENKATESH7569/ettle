# Fixtures from other Darg Labs tools

Small, real outputs of the tools ettle imports from, committed so the importers
are tested against the formats as the tools write them.

- `worldir/plate_bracket.cell.json` and `worldir/bearing_housing.dfm.json`:
  `worldir cell --json` and `worldir dfm --json` (schemas `worldir.cell.v1` and
  `worldir.dfm.v1`) run on worldir's own invented test parts
  (`tests/fixtures/step/` in [worldir](https://github.com/darg-labs/worldir), commit `2897834`).
- `graith/*.json`: two `graith/0.1` evaluation receipts from
  [graith](https://github.com/darg-labs/graith) (commit `1f38b0c`), one written by
  `graith eval` and one imported from haud's results. Their `episodes` lists are
  cut to the first three to keep the files small; everything else is unchanged,
  so the summary `metrics` still describe every episode.

- `haud/*.json`: two `haud/report-0.1` run reports from
  [haud](https://github.com/darg-labs/haud) (commit `ab6045f`,
  `receipts/report/`, written by `examples/run_report.py`): a uniform random
  policy on the field8 hazard grid with the hazard cells as rules, and the same
  policy with no rules (the control). Unchanged.

- `waremax/*.yaml` and `waremax/*.report.json`: two scenarios written by
  `waremax generate --preset battery_test --seed 7` and `--preset quick
  --seed 7`, and the `report.json` that `waremax run --scenario <file>
  --output-dir <dir>` wrote for each, from
  [waremax](https://github.com/darg-labs/waremax) commit `692cf94` (v0.2.1).
  `battery_test` has the `sla`, `congestion`, `battery` and `reliability`
  sections; `quick` only `sla` and `reliability`. Unchanged. (Re-running
  gives the same numbers; the order of tied entries in the congestion
  rankings can differ, which the importer does not read.)
