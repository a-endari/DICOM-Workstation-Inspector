"""Deterministic, self-contained report exporters."""

from __future__ import annotations

import csv
import html
import io
import json

from .models import Report


def export_json(report: Report) -> str:
    return (
        json.dumps(report.as_dict(), ensure_ascii=True, indent=2, sort_keys=True) + "\n"
    )


def export_csv(report: Report) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["rule_id", "severity", "message", "tag"])
    for finding in sorted(
        report.findings, key=lambda x: (x.rule_id, x.severity, x.tag or "")
    ):
        writer.writerow(
            [
                finding.rule_id,
                finding.severity,
                finding.message,
                finding.tag or "",
            ]
        )
    return output.getvalue()


def export_html(report: Report) -> str:
    rows = "".join(
        "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
            *(
                html.escape(str(value or ""))
                for value in (item.rule_id, item.severity, item.message, item.tag)
            )
        )
        for item in sorted(
            report.findings, key=lambda x: (x.rule_id, x.severity, x.tag or "")
        )
    )
    return (
        "<!doctype html><meta charset='utf-8'><title>DICOM validation report</title>"
        f"<h1>Profile: {html.escape(report.profile_id)}</h1>"
        "<table><tr><th>Rule</th><th>Severity</th><th>Message</th><th>Tag</th>"
        f"</tr>{rows}</table>\n"
    )
