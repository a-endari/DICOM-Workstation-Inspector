"""``send`` subcommand — DICOM Storage SCU."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydicom.dataset import Dataset


def add_parser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    p = subparsers.add_parser(
        "send",
        help="send DICOM file(s) to a remote Storage SCP",
        description=(
            "Send one or more DICOM objects to a remote DICOM Storage SCP "
            "(e.g. another instance of dicom-inspector in receive mode, or a PACS).\n\n"
            "TARGET must be in the form HOST:PORT, e.g. 192.168.1.5:11112.\n\n"
            "You can send real files, all files in a folder, or a synthetic test "
            "object of a specific print size (no real file needed).\n\n"
            "Requires the 'networking' extra:  uv sync --extra networking\n\n"
            "Examples:\n"
            "  dicom-inspector send 192.168.1.5:11112 scan.dcm\n"
            "  dicom-inspector send 192.168.1.5:11112 scan1.dcm scan2.dcm\n"
            "  dicom-inspector send 192.168.1.5:11112 --dir ./studies/\n"
            "  dicom-inspector send 192.168.1.5:11112 --size 8x10\n"
            "  dicom-inspector send 192.168.1.5:11112 scan.dcm --dry-run\n"
            "  dicom-inspector send 127.0.0.1:11112 --size 8x10 --ae-title MY_PACS"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "target",
        metavar="HOST:PORT",
        help="remote receiver address, e.g. 192.168.1.5:11112",
    )
    p.add_argument(
        "files",
        nargs="*",
        metavar="FILE",
        help="DICOM file(s) to send",
    )
    p.add_argument(
        "--dir",
        metavar="DIR",
        help="recursively send all DICOM files found in DIR",
    )
    p.add_argument(
        "--size",
        metavar="WxH",
        help=(
            "send a synthetic Secondary Capture of this print size in inches "
            "(e.g. 8x10) — no real file needed, useful for testing a receiver"
        ),
    )
    p.add_argument(
        "--dpi",
        type=int,
        default=150,
        metavar="DPI",
        help="resolution for --size synthetic objects in dots per inch (default: 150)",
    )
    p.add_argument(
        "--ae-title",
        default="DICOM_INSPECTOR",
        metavar="AE",
        help=(
            "remote AE Title — Application Entity Title of the receiving system "
            "(default: DICOM_INSPECTOR)"
        ),
    )
    p.add_argument(
        "--local-ae",
        default="DICOM_INSPECTOR",
        metavar="AE",
        help="local AE Title for this sender (default: DICOM_INSPECTOR)",
    )
    p.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        metavar="SEC",
        help="association timeout in seconds (default: 10)",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "validate files and report what would be sent without actually sending — "
            "useful for checking files before a real transfer"
        ),
    )


def _require_networking() -> bool:
    try:
        import pynetdicom  # noqa: F401

        return True
    except ImportError:
        print(
            "ERROR  The 'networking' extra is required for the send command.\n"
            "       Install it with:  uv sync --extra networking",
            file=sys.stderr,
        )
        return False


def _parse_target(target: str) -> tuple[str, int] | None:
    parts = target.rsplit(":", 1)
    if len(parts) != 2:
        print(
            "ERROR  TARGET must be HOST:PORT, e.g. 192.168.1.5:11112 — "
            f"got: {target!r}",
            file=sys.stderr,
        )
        return None
    host = parts[0]
    try:
        port = int(parts[1])
    except ValueError:
        print(f"ERROR  PORT must be an integer — got: {parts[1]!r}", file=sys.stderr)
        return None
    if not 1 <= port <= 65535:
        print(f"ERROR  PORT must be between 1 and 65535 — got: {port}", file=sys.stderr)
        return None
    return host, port


def _make_synthetic(width_in: float, height_in: float, dpi: int) -> Dataset:
    import numpy as np

    from dicom_inspector.factory import make_secondary_capture

    cols = int(width_in * dpi)
    rows = int(height_in * dpi)
    # Simple grayscale gradient test pattern
    ramp = np.linspace(0, 255, cols, dtype=np.uint8)
    pixels = np.tile(ramp, (rows, 1))
    return make_secondary_capture(pixels)


def _collect_files(file_args: list[str], dir_arg: str | None) -> list[Path]:
    paths: list[Path] = []
    for f in file_args:
        paths.append(Path(f))
    if dir_arg:
        folder = Path(dir_arg)
        if not folder.is_dir():
            print(f"ERROR  --dir path is not a directory: {dir_arg}", file=sys.stderr)
        else:
            paths.extend(sorted(folder.rglob("*")))
    return paths


def run(args: argparse.Namespace) -> int:
    if not _require_networking():
        return 1

    addr = _parse_target(args.target)
    if addr is None:
        return 2
    host, port = addr

    from dicom_inspector.core import load_dicom_file
    from dicom_inspector.core.models import FileStatus
    from dicom_inspector.networking.config import NetworkConfig
    from dicom_inspector.networking.storage_service import send_file

    config = NetworkConfig(
        host=host,
        port=port,
        ae_title=args.ae_title,
        timeout=args.timeout,
    )

    sent = skipped = failed = 0
    any_failure = False

    # --- synthetic object ---
    if args.size:
        try:
            parts = args.size.lower().split("x")
            if len(parts) != 2:
                raise ValueError
            w, h = float(parts[0]), float(parts[1])
        except ValueError:
            print(
                f"ERROR  --size must be WxH in inches, e.g. 8x10 — got: {args.size!r}",
                file=sys.stderr,
            )
            return 2

        label = f"synthetic {args.size} inch object"
        if args.dry_run:
            print(f"DRY-RUN   {label}  →  {host}:{port}  (would send)")
            return 0

        try:
            import os
            import tempfile

            from pydicom import dcmwrite

            ds = _make_synthetic(w, h, args.dpi)
            with tempfile.NamedTemporaryFile(suffix=".dcm", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            dcmwrite(str(tmp_path), ds)
            try:
                result = send_file(config, tmp_path, args.ae_title)
            finally:
                os.unlink(tmp_path)

            if result.success:
                print(
                    f"SENT      {label}  →  {host}:{port}  "
                    f"status 0x{result.status:04X}  OK"
                )
                sent += 1
            else:
                print(
                    f"FAILED    {label}  →  {host}:{port}  {result.message}",
                    file=sys.stderr,
                )
                failed += 1
                any_failure = True
        except Exception as exc:  # noqa: BLE001
            print(f"FAILED    {label}  →  {host}:{port}  {exc}", file=sys.stderr)
            failed += 1
            any_failure = True

        print(f"\nSession: {sent} sent, {failed} failed.")
        return 1 if any_failure else 0

    # --- file(s) ---
    paths = _collect_files(args.files or [], args.dir)
    if not paths:
        print(
            "ERROR  No files specified. Provide FILE arguments, --dir DIR, "
            "or --size WxH.",
            file=sys.stderr,
        )
        return 2

    for path in paths:
        if not path.is_file():
            continue
        dicom_file = load_dicom_file(path)
        if dicom_file.status != FileStatus.VALID:
            print(f"SKIPPED   {path.name}  not a valid DICOM Part 10 file")
            skipped += 1
            continue

        if args.dry_run:
            sop = str(getattr(dicom_file.dataset, "SOPClassUID", "unknown"))
            print(f"DRY-RUN   {path.name}  SOP={sop}  →  {host}:{port}  (would send)")
            sent += 1
            continue

        result = send_file(config, path, args.ae_title)
        if result.success:
            status_hex = f"0x{result.status:04X}" if result.status is not None else "?"
            print(f"SENT      {path.name}  →  {host}:{port}  status {status_hex}  OK")
            sent += 1
        else:
            print(
                f"FAILED    {path.name}  →  {host}:{port}  {result.message}",
                file=sys.stderr,
            )
            failed += 1
            any_failure = True

    verb = "would send" if args.dry_run else "sent"
    print(f"\nSession: {sent} {verb}, {skipped} skipped, {failed} failed.")
    return 1 if any_failure else 0
