"""Read JUnit XML reports without modifying the test rig's output."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from ettle.connectors.base import Connector, FetchResult, Record
from ettle.errors import EttleError


class JunitConnector(Connector):
    type = "junit"

    def fetch(self, watermark: Any = None) -> FetchResult:
        pattern = str(self.options.get("path") or "")
        if any(c in pattern for c in "*?["):
            paths = sorted(p for p in self.project_dir.glob(pattern) if p.is_file())
        else:
            paths = [self.path()]
        if not paths:
            # An empty snapshot would retire all the source's previous results.
            raise EttleError("source_error", f"{self.name}: no reports matched {pattern}")
        reports = {}
        for path in paths:
            label = path.relative_to(self.project_dir) if path.is_relative_to(self.project_dir) else path
            try:
                reports[label.as_posix()] = path.read_bytes()
            except OSError as exc:
                raise EttleError("source_error", f"{self.name}: cannot read {label}") from exc
        return FetchResult(raw=reports, complete=True)

    def normalize(self, raw: dict[str, bytes]) -> list[Record]:
        records = []
        seen = set()
        mapping = self.options.get("requirements", {})
        if not isinstance(mapping, dict):
            raise EttleError("validation_error", "junit requirements must map test names to IDs")
        for path, xml in raw.items():
            try:
                root = ET.fromstring(xml)
            except (ET.ParseError, LookupError, ValueError) as exc:
                raise EttleError("source_error", f"{path}: invalid XML: {exc}") from exc
            if root.tag.split("}")[-1] not in ("testsuite", "testsuites"):
                raise EttleError("source_error", f"{path}: expected testsuite or testsuites")
            for case in root.iterfind(".//{*}testcase"):
                name = case.get("name", "").strip()
                if not name:
                    raise EttleError("source_error", f"{path}: testcase has no name")
                classname = case.get("classname", "").strip()
                key = f"{classname}.{name}" if classname else name
                if key in seen:
                    raise EttleError("source_error", f"{path}: duplicate testcase {key}")
                seen.add(key)
                tags = {child.tag.split("}")[-1] for child in case}
                result = "pass"
                if tags & {"failure", "error"}:
                    result = "fail"
                elif "skipped" in tags:
                    result = "inconclusive"
                ids = mapping.get(key, mapping.get(name, []))
                requirements = list(ids) if isinstance(ids, list) else [ids]
                for prop in case.findall("./{*}properties/{*}property[@name='requirement']"):
                    value = (prop.get("value") or prop.text or "").strip()
                    if value and value not in requirements:
                        requirements.append(value)
                data = {
                    "result": result,
                    "requirements": requirements,
                    "evidence": [path],
                }
                if "stage" in self.options:
                    data["stage"] = self.options["stage"]
                records.append(Record("test_run", key, data, locator=path))
        return records
