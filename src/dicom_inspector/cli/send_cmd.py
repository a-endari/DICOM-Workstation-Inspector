"""``send`` subcommand — DICOM Storage SCU."""

from __future__ import annotations

import argparse
import math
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
            "ERROR  TARGET must be HOST:PORT (IPv6 hosts in brackets), "
            f"e.g. 192.168.1.5:11112 — got: {target!r}",
            file=sys.stderr,
        )
        return None
    host, port_text = parts[0].strip(), parts[1]
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if not host or any(char.isspace() for char in host) or ":" in host:
        print(
            f"ERROR  TARGET must be HOST:PORT with a non-empty host — got: {target!r}",
            file=sys.stderr,
        )
        return None
    try:
        port = int(port_text)
    except ValueError:
        print(f"ERROR  PORT must be an integer — got: {port_text!r}", file=sys.stderr)
        return None
    if not 1 <= port <= 65535:
        print(f"ERROR  PORT must be between 1 and 65535 — got: {port}", file=sys.stderr)
        return None
    return host, port


# A synthetic transfer is a connectivity check, not an unbounded allocator.
MAX_SYNTHETIC_PIXELS = 100_000_000


def _synthetic_dimensions(size: str, dpi: int) -> tuple[int, int] | None:
    """Convert WxH inches to integer pixels, bounded before allocating memory."""
    parts = size.lower().split("x")
    if len(parts) != 2 or isinstance(dpi, bool) or not isinstance(dpi, int) or dpi <= 0:
        return None
    try:
        width_in, height_in = (float(part) for part in parts)
    except ValueError:
        return None
    if not all(math.isfinite(value) and value > 0 for value in (width_in, height_in)):
        return None
    try:
        width, height = int(width_in * dpi), int(height_in * dpi)
    except (ValueError, OverflowError):
        return None
    if width < 1 or height < 1 or width * height > MAX_SYNTHETIC_PIXELS:
        return None
    return width, height


def _make_synthetic(width_in: float, height_in: float, dpi: int) -> Dataset:
    """Build the public test-pattern helper from validated inch dimensions."""
    dims = _synthetic_dimensions(f"{width_in}x{height_in}", dpi)
    if dims is None:
        raise ValueError(
            "Synthetic image must have positive finite dimensions, positive "
            f"integer DPI and at most {MAX_SYNTHETIC_PIXELS:,} pixels."
        )
    return _make_synthetic_from_dims(*dims)


def _make_synthetic_from_dims(cols: int, rows: int) -> Dataset:
    import numpy as np

    from dicom_inspector.factory import make_secondary_capture

    # Simple grayscale gradient test pattern
    ramp = np.linspace(0, 255, cols, dtype=np.uint8)
    pixels = np.tile(ramp, (rows, 1))
    return make_secondary_capture(pixels)


def _collect_files(
    file_args: list[str], dir_arg: str | None
) -> tuple[list[Path], bool]:
    """Return candidate paths and whether all explicitly named inputs exist."""
    paths = [Path(f) for f in file_args]
    ok = True
    for raw, path in zip(file_args, paths, strict=True):
        if not path.exists():
            print(f"ERROR  specified path does not exist: {raw}", file=sys.stderr)
            ok = False
    if dir_arg is not None:
        folder = Path(dir_arg)
        if not folder.is_dir():
            print(f"ERROR  --dir path is not a directory: {dir_arg}", file=sys.stderr)
            ok = False
        else:
            paths.extend(sorted(p for p in folder.rglob("*") if p.is_file()))
    return paths, ok


def _send_one(config: object, path: Path, remote_ae: str) -> tuple[bool, str]:
    """Send one file; never let a transport exception abort the remaining batch."""
    from dicom_inspector.networking.storage_service import send_file

    try:
        result = send_file(config, path, remote_ae)  # type: ignore[arg-type]
        return result.success, result.message
    except Exception as exc:  # noqa: BLE001 - isolate unexpected transport errors per file
        return False, f"{type(exc).__name__}: {exc}"


def run(args: argparse.Namespace) -> int:
    if not _require_networking():
        return 1

    addr = _parse_target(args.target)
    if addr is None:
        return 2
    host, port = addr

    from dicom_inspector.networking.config import NetworkConfig

    try:
        timeout = float(args.timeout)
        config = NetworkConfig(
            host=host,
            port=port,
            ae_title=args.local_ae,
            timeout=timeout,
        )
        # The remote title is sent as Called AE Title, not used as our own title.
        from dicom_inspector.networking.config import validate_ae_title

        validate_ae_title(args.ae_title)
    except (TypeError, ValueError) as exc:
        print(f"ERROR  Invalid network option: {exc}", file=sys.stderr)
        return 2

    sent = skipped = failed = 0

    # --- synthetic object ---
    if args.size is not None:
        dims = _synthetic_dimensions(args.size, args.dpi)
        if dims is None:
            print(
                "ERROR  --size must be positive WxH inches and --dpi a positive "
                f"integer, producing at most {MAX_SYNTHETIC_PIXELS:,} pixels "
                "(e.g. --size 8x10 --dpi 150).",
                file=sys.stderr,
            )
            return 2
        cols, rows = dims
        label = f"synthetic {args.size} inch object ({cols}x{rows} px, {args.dpi} dpi)"
        if args.dry_run:
            print(f"DRY-RUN   {label}  →  {host}:{port}  (would send)")
            return 0

        import tempfile

        from pydicom import dcmwrite

        try:
            with tempfile.TemporaryDirectory(prefix="dicom-send-") as tmp_dir:
                tmp_path = Path(tmp_dir) / "synthetic.dcm"
                ds = _make_synthetic_from_dims(cols, rows)
                dcmwrite(tmp_path, ds, enforce_file_format=True)
                success, message = _send_one(config, tmp_path, args.ae_title)
        except (OSError, ValueError, ImportError, MemoryError) as exc:
            print(f"FAILED    {label}  →  {host}:{port}  {exc}", file=sys.stderr)
            failed += 1
        else:
            if success:
                print(f"SENT      {label}  →  {host}:{port}  status 0x0000  OK")
                sent += 1
            else:
                print(
                    f"FAILED    {label}  →  {host}:{port}  {message}", file=sys.stderr
                )
                failed += 1
        print(f"\nSession: {sent} sent, {failed} failed.")
        return 1 if failed else 0

    # --- file(s) ---
    paths, inputs_ok = _collect_files(args.files or [], args.dir)
    if not paths:
        print(
            "ERROR  No usable files. Provide FILE arguments, --dir DIR, or --size WxH.",
            file=sys.stderr,
        )
        return 2

    from dicom_inspector.core import load_dicom_file
    from dicom_inspector.core.models import FileStatus

    for path in paths:
        if not path.is_file():
            if path.exists():
                print(f"SKIPPED   {path}  not a regular file", file=sys.stderr)
                skipped += 1
            continue
        try:
            dicom_file = load_dicom_file(path)
        except (OSError, ValueError) as exc:
            print(f"SKIPPED   {path.name}  could not be read: {exc}", file=sys.stderr)
            skipped += 1
            continue
        if dicom_file.status != FileStatus.VALID:
            print(
                f"SKIPPED   {path.name}  not a valid DICOM Part 10 file",
                file=sys.stderr,
            )
            skipped += 1
            continue

        if args.dry_run:
            sop = str(getattr(dicom_file.dataset, "SOPClassUID", "unknown"))
            print(f"DRY-RUN   {path.name}  SOP={sop}  →  {host}:{port}  (would send)")
            sent += 1
            continue

        success, message = _send_one(config, path, args.ae_title)
        if success:
            print(f"SENT      {path.name}  →  {host}:{port}  status 0x0000  OK")
            sent += 1
        else:
            print(
                f"FAILED    {path.name}  →  {host}:{port}  {message}", file=sys.stderr
            )
            failed += 1

    verb = "would send" if args.dry_run else "sent"
    print(f"\nSession: {sent} {verb}, {skipped} skipped, {failed} failed.")
    # Missing inputs, unusable selections and failed transfers all produce a
    # nonzero status. A deliberate skip of an explicitly named non-DICOM file
    # is reported but is not a transport failure.
    return 1 if failed or not inputs_ok or (sent == 0 and args.dry_run) else 0
