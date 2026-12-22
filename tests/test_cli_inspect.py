"""Tests for the ``dicom-inspector inspect`` CLI subcommand."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydicom import dcmread

from dicom_inspector.core.privacy import MASK
from dicom_inspector.main import main
from dicom_inspector.validation import Severity, validate_file
from tests.factories import (
    make_basic_dataset,
    make_conforming_ct_dataset,
    write_dicom,
)


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    rc = main(list(argv))
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


@pytest.fixture
def conforming_path(tmp_path: Path) -> Path:
    return write_dicom(make_conforming_ct_dataset(), tmp_path / "conforming.dcm")


@pytest.fixture
def errors_path(tmp_path: Path) -> Path:
    # Deliberately incomplete CT instance: produces only error findings.
    return write_dicom(make_basic_dataset(), tmp_path / "errors.dcm")


@pytest.fixture
def warning_path(tmp_path: Path) -> Path:
    good = write_dicom(make_conforming_ct_dataset(), tmp_path / "good.dcm")
    ds = dcmread(good)
    # Unregistered Transfer Syntax UID: produces exactly one warning finding.
    ds.file_meta.TransferSyntaxUID = "1.2.3.4.5.6"
    path = tmp_path / "warning.dcm"
    ds.save_as(path, enforce_file_format=True)
    return path


def test_inspect_without_findings_prints_summary_and_exits_zero(
    conforming_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc, out, err = _run(capsys, "inspect", str(conforming_path))
    assert rc == 0
    assert err == ""
    assert "Validation (ct profile): 0 errors, 0 warnings" in out
    assert "File       : conforming.dcm" in out


def test_inspect_with_errors_reports_counts_and_exits_one(
    errors_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = validate_file(errors_path)
    n_errors = report.severity_counts[Severity.ERROR]
    assert n_errors > 1  # exercises the plural branch

    rc, out, err = _run(capsys, "inspect", str(errors_path))
    assert rc == 1
    assert err == ""
    assert f"Validation (ct profile): {n_errors} errors, 0 warnings" in out
    assert "  ERROR    CT-IMAGE-001" in out


def test_inspect_with_single_warning_exits_zero(
    warning_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = validate_file(warning_path)
    assert report.severity_counts == {
        Severity.ERROR: 0,
        Severity.WARNING: 1,
        Severity.INFO: 0,
    }

    rc, out, err = _run(capsys, "inspect", str(warning_path))
    assert rc == 0
    assert err == ""
    assert "Validation (ct profile): 0 errors, 1 warning\n" in out
    assert "  WARNING  BASE-TRANSFER-SYNTAX-001" in out


def test_inspect_no_validate_skips_findings(
    errors_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc, out, err = _run(capsys, "inspect", str(errors_path), "--no-validate")
    assert rc == 0
    assert err == ""
    assert "Validation" not in out


def test_inspect_tags_masks_identifiers_by_default(
    conforming_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc, out, err = _run(capsys, "inspect", str(conforming_path), "--tags")
    assert rc == 0
    assert err == ""
    assert "SYNTHETIC^TEST" not in out
    assert "SYNTHETIC-0001" not in out
    patient_name_line = next(
        line for line in out.splitlines() if "PatientName" in line
    )
    assert MASK in patient_name_line
    # Non-sensitive technical values remain visible.
    assert "CT Image Storage" in out


def test_inspect_tags_no_mask_reveals_identifiers(
    conforming_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc, out, err = _run(
        capsys, "inspect", str(conforming_path), "--tags", "--no-mask"
    )
    assert rc == 0
    assert err == ""
    assert "SYNTHETIC^TEST" in out


def test_inspect_group_filters_metadata_but_still_validates(
    errors_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc, out, err = _run(capsys, "inspect", str(errors_path), "--group", "patient")
    assert rc == 1
    assert err == ""
    assert "(0010,0010)" in out
    # Image-group technical tags are filtered out.
    assert "(0028,0010)" not in out
    assert "Validation (ct profile):" in out


@pytest.mark.parametrize("fmt", ["json", "csv", "html"])
def test_inspect_exports_findings(
    fmt: str,
    errors_path: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    out_file = tmp_path / f"report.{fmt}"
    rc, out, err = _run(
        capsys,
        "inspect",
        str(errors_path),
        "--export",
        fmt,
        "--out",
        str(out_file),
    )
    assert rc == 1
    assert err == ""
    assert f"Report written to {out_file}" in out
    exported = out_file.read_text(encoding="utf-8")
    assert "CT-IMAGE-001" in exported
    if fmt == "json":
        data = json.loads(exported)
        assert data["profile_id"] == "ct"
        assert data["severity_counts"] == {"error": len(data["findings"])}
        assert data["findings"]
    elif fmt == "csv":
        assert exported.splitlines()[0] == "rule_id,severity,message,tag"
    else:
        assert "<table>" in exported
