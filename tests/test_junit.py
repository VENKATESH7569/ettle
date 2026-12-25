import pytest

from ettle.connectors import make
from ettle.errors import EttleError
from ettle.model import TestRun
from ettle.workspace import SourceConfig


def connector(folder, path="reports/*.xml", **options):
    source = SourceConfig(name="rig", type="junit", path=path, **options)
    return make(source, folder)


def test_junit_results_and_evidence(tmp_path):
    path = tmp_path / "bench.xml"
    path.write_text("""<testsuite>
        <testcase classname="Motor" name="stop">
          <properties>
            <property name="requirement" value="REQ-03"/>
            <property name="requirement" value="REQ-04"/>
          </properties>
        </testcase>
        <testcase name="cool"><failure/></testcase>
        <testcase name="start"><error/></testcase>
        <testcase name="spin"><skipped/></testcase>
    </testsuite>""")
    src = connector(tmp_path, "bench.xml", stage="bench",
                    requirements={"Motor.stop": ["REQ-03"], "cool": "REQ-05"})
    result = src.run()
    assert result.complete
    assert all(r.kind == "test_run" for r in result.records)
    runs = [TestRun(id=r.object_id, **r.data) for r in result.records]
    assert [(r.id, r.result) for r in runs] == [
        ("Motor.stop", "pass"), ("cool", "fail"), ("start", "fail"), ("spin", "inconclusive")
    ]
    assert runs[0].requirements == ["REQ-03", "REQ-04"]
    assert runs[1].requirements == ["REQ-05"]
    assert all(r.evidence == ["bench.xml"] and r.stage == "bench" for r in runs)
    path.unlink()
    assert src.normalize(result.raw) == result.records


def test_junit_glob_is_ordered_and_reads_nested_suites(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    for name in ("b", "a"):
        (reports / f"{name}.xml").write_text(
            f'<testsuites xmlns="urn:junit"><testsuite><testcase name="{name}"/></testsuite></testsuites>'
        )
    rows = connector(tmp_path).run().records
    assert [(r.object_id, r.data["evidence"]) for r in rows] == [
        ("a", ["reports/a.xml"]), ("b", ["reports/b.xml"])
    ]
    assert "stage" not in rows[0].data


@pytest.mark.parametrize("xml", [
    "<testsuite>", "<other/>", "<testsuite><testcase/></testsuite>",
    '<testsuite><testcase name="stop"/><testcase name="stop"><error/></testcase></testsuite>',
])
def test_bad_report_names_source(tmp_path, xml):
    (tmp_path / "bad.xml").write_text(xml)
    with pytest.raises(EttleError, match="bad.xml") as exc:
        connector(tmp_path, "bad.xml").run()
    assert exc.value.code == "source_error"


def test_missing_reports_cannot_retire_previous_results(tmp_path):
    with pytest.raises(EttleError, match="no reports matched"):
        connector(tmp_path).run()
