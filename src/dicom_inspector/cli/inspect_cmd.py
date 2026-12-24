"""``inspect`` subcommand — display metadata, pixel summary and validation findings."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dicom_inspector.core import (
    flatten_dataset,
    group_elements,
    load_dicom_file,
    mask_value,
)
from dicom_inspector.core.models import FileStatus, MetadataGroup
from dicom_inspector.reports import (
    Report,
    ReportFinding,
    export_csv,
    export_html,
    export_json,
)
from dicom_inspector.validation import Severity, validate_dataset

_GROUP_NAMES = {g.value.lower(): g for g in MetadataGroup}

_EXPORTERS = {
    "json": export_json,
    "csv": export_csv,
    "html": export_html,
}


def add_parser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    p = subparsers.add_parser(
        "inspect",
        help="display metadata, pixel info and validation findings for a DICOM file",
        description=(
            "Open a DICOM Part 10 file and display a structured summary of its "
            "metadata, pixel data attributes and validation findings.\n\n"
            "Identifier values (patient name, ID, dates) are masked by default. "
            "Use --no-mask to reveal them for the current session only.\n\n"
            "Examples:\n"
            "  dicom-inspector inspect scan.dcm\n"
            "  dicom-inspector inspect scan.dcm --tags\n"
            "  dicom-inspector inspect scan.dcm --group image\n"
            "  dicom-inspector inspect scan.dcm --profile ct --export html "
            "--out report.html\n"
            "  dicom-inspector inspect scan.dcm --no-validate"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("file", metavar="DICOM_FILE", help="path to the DICOM file")
    p.add_argument(
        "--tags",
        action="store_true",
        help="print the full flattened metadata table (all tags)",
    )
    p.add_argument(
        "--group",
        metavar="GROUP",
        choices=list(_GROUP_NAMES),
        help=("limit metadata output to one group: " + ", ".join(_GROUP_NAMES)),
    )
    p.add_argument(
        "--no-mask",
        action="store_true",
        help="show identifier values (patient name, ID, dates) — session-scoped only",
    )
    p.add_argument(
        "--profile",
        metavar="PROFILE",
        choices=["base", "ct", "mr", "sc"],
        default=None,
        help=(
            "validation profile to use (default: auto-selected from SOP Class UID). "
            "Choices: base, ct, mr, sc"
        ),
    )
    p.add_argument(
        "--no-validate",
        action="store_true",
        help="skip validation and do not print findings",
    )
    p.add_argument(
        "--export",
        metavar="FORMAT",
        choices=list(_EXPORTERS),
        help="export a validation report: json, csv or html",
    )
    p.add_argument(
        "--out",
        metavar="FILE",
        help="output file for --export (default: print to stdout)",
    )


def run(args: argparse.Namespace) -> int:
    path = Path(args.file)
    dicom_file = load_dicom_file(path)

    if dicom_file.status != FileStatus.VALID or dicom_file.dataset is None:
        _status_label = {
            FileStatus.NOT_DICOM: "not a DICOM Part 10 file",
            FileStatus.UNREADABLE: "file could not be read",
            FileStatus.PARSE_ERROR: "DICOM could not be parsed",
            FileStatus.TOO_LARGE: "file exceeds the size limit",
        }.get(dicom_file.status, dicom_file.status.value)
        print(
            f"ERROR  {path.name}  {_status_label}",
            file=sys.stderr,
        )
        return 2

    ds = dicom_file.dataset

    size_kb = dicom_file.file_size_bytes / 1024
    size_str = f"{size_kb:.0f} KB" if size_kb < 1024 else f"{size_kb / 1024:.1f} MB"

    sop_class = str(getattr(ds, "SOPClassUID", "unknown"))
    sop_desc = getattr(ds.file_meta, "MediaStorageSOPClassUID", None)
    sop_name = getattr(sop_desc, "name", None) if sop_desc else None
    sop_display = f"{sop_name} ({sop_class})" if sop_name else sop_class

    ts_name = (
        dicom_file.transfer_syntax_name or dicom_file.transfer_syntax_uid or "unknown"
    )
    modality = str(getattr(ds, "Modality", ""))
    rows = getattr(ds, "Rows", None)
    cols = getattr(ds, "Columns", None)
    frames = getattr(ds, "NumberOfFrames", 1)
    bits = getattr(ds, "BitsStored", None)
    pixel_rep = getattr(ds, "PixelRepresentation", 0)
    photometric = str(getattr(ds, "PhotometricInterpretation", ""))
    wc = getattr(ds, "WindowCenter", None)
    ww = getattr(ds, "WindowWidth", None)

    dim_str = ""
    if rows and cols:
        dim_str = f"{cols} x {rows}"
        if frames and int(frames) > 1:
            dim_str += f"  ×  {frames} frames"

    pixel_str = ""
    if bits:
        sign = "signed" if pixel_rep else "unsigned"
        pixel_str = f"{bits}-bit {sign}"
        if photometric:
            pixel_str += f", {photometric}"
        if wc is not None and ww is not None:
            pixel_str += f", window {wc}/{ww}"

    print(f"File       : {path.name}  ({size_str})")
    print(f"SOP Class  : {sop_display}")
    print(f"Transfer   : {ts_name}")
    if modality:
        print(f"Modality   : {modality}")
    if dim_str:
        print(f"Dimensions : {dim_str}")
    if pixel_str:
        print(f"Pixel data : {pixel_str}")

    # --- metadata ---
    if args.tags or args.group:
        elements = flatten_dataset(ds)
        if args.group:
            target_group = _GROUP_NAMES[args.group]
            grouped = group_elements(elements)
            elements = grouped.get(target_group, ())
        print()
        for el in elements:
            value = el.value if args.no_mask else mask_value(el.value, el.sensitivity)
            print(f"  {el.tag}  {el.keyword or el.tag:<40}  {value}")

    # --- validation ---
    exit_code = 0
    if not args.no_validate:
        report = validate_dataset(ds, profile=args.profile)
        counts = report.severity_counts
        errors = counts[Severity.ERROR]
        warnings = counts[Severity.WARNING]
        summary = (
            f"{errors} error{'s' if errors != 1 else ''}, "
            f"{warnings} warning{'s' if warnings != 1 else ''}"
        )
        print(f"\nValidation ({report.profile_id} profile): {summary}")

        for finding in report.findings:
            tag_str = f"  {finding.tag}" if finding.tag else ""
            print(
                f"  {finding.severity.value.upper():<8} {finding.rule_id:<22} "
                f"{finding.message}{tag_str}"
            )

        if errors:
            exit_code = 1

        # --- export ---
        if args.export:
            report_findings = [
                ReportFinding(
                    rule_id=f.rule_id,
                    severity=f.severity.value,
                    message=f.message,
                    tag=f.tag,
                )
                for f in report.findings
            ]
            export_report = Report(
                profile_id=report.profile_id,
                findings=tuple(report_findings),
            )
            exporter = _EXPORTERS[args.export]
            output = exporter(export_report)
            if args.out:
                Path(args.out).write_text(output, encoding="utf-8")
                print(f"\nReport written to {args.out}")
            else:
                print(output)

    return exit_code
