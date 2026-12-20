from __future__ import annotations

import json

from dicom_inspector.database import Repository, connect
from dicom_inspector.reports import (
    Report,
    ReportFinding,
    export_csv,
    export_html,
    export_json,
)


def test_repository_persists_records_and_settings(tmp_path) -> None:
    path = tmp_path / "history.sqlite"
    repository = Repository(connect(path))
    inspection = repository.create_inspection()
    repository.add_file(inspection.id, "a" * 64, 12, "valid")
    repository.add_finding(
        inspection.id, "RULE-1", "warning", "unsafe <value>", "0010,0010"
    )
    repository.set_setting("theme", "dark")
    assert repository.findings(inspection.id)[0]["rule_id"] == "RULE-1"
    assert repository.get_setting("theme") == "dark"
    repository.connection.close()
    reopened = Repository(connect(path))
    assert reopened.get_setting("theme") == "dark"


def test_report_exporters_are_deterministic_and_escape_html() -> None:
    report = Report("base", (ReportFinding("B", "error", "<script>alert(1)</script>"),))
    assert json.loads(export_json(report))["profile_id"] == "base"
    assert "<script>" not in export_html(report)
    assert "&lt;script&gt;" in export_html(report)
    assert "rule_id,severity,message,tag" in export_csv(report)


def test_database_enables_foreign_keys() -> None:
    connection = connect(":memory:")
    assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    connection.close()
