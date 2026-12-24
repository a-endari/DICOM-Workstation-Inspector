"""``receive`` subcommand — DICOM Storage SCP / Printer SCP with live output."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path


def add_parser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    p = subparsers.add_parser(
        "receive",
        help=(
            "start a DICOM receiver (Storage SCP or Printer SCP) and show live results"
        ),
        description=(
            "Start a local DICOM receiver and display a live log of every object "
            "received, including a validation summary for each one.\n\n"
            "The receiver binds to the specified host and port and accepts incoming "
            "C-STORE associations (storage mode) or Print Management associations "
            "(printer mode). Press Ctrl-C to stop.\n\n"
            "Requires the 'networking' extra:  uv sync --extra networking\n\n"
            "Examples:\n"
            "  dicom-inspector receive\n"
            "  dicom-inspector receive --port 11112 --ae-title MY_SCP\n"
            "  dicom-inspector receive --host 0.0.0.0 --storage-dir ./received\n"
            "  dicom-inspector receive --mode printer --port 11113\n"
            "  dicom-inspector receive --no-validate"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--port",
        type=int,
        default=11112,
        metavar="PORT",
        help="TCP port to listen on (default: 11112)",
    )
    p.add_argument(
        "--host",
        default="0.0.0.0",  # noqa: S104 - documented default; use --host to restrict
        metavar="HOST",
        help=(
            "network interface to bind — use 127.0.0.1 for localhost only, "
            "0.0.0.0 for all interfaces (default: 0.0.0.0)"
        ),
    )
    p.add_argument(
        "--ae-title",
        default="DICOM_INSPECTOR",
        metavar="AE",
        help=(
            "local AE Title — Application Entity Title, the DICOM name for this "
            "service (1–16 characters, default: DICOM_INSPECTOR)"
        ),
    )
    p.add_argument(
        "--storage-dir",
        default="./received",
        metavar="DIR",
        help="directory where received DICOM objects are stored (default: ./received)",
    )
    p.add_argument(
        "--max-file-size",
        type=int,
        default=256,
        metavar="MB",
        help="reject incoming objects larger than this size in MB (default: 256)",
    )
    p.add_argument(
        "--quota",
        type=int,
        default=1,
        metavar="GB",
        help=(
            "stop accepting when the storage directory exceeds this size in GB "
            "(default: 1)"
        ),
    )
    p.add_argument(
        "--mode",
        choices=["storage", "printer"],
        default="storage",
        help=(
            "receiver mode: 'storage' accepts C-STORE (DICOM image transfer), "
            "'printer' accepts Print Management operations (default: storage)"
        ),
    )
    p.add_argument(
        "--no-validate",
        action="store_true",
        help="skip per-object validation display",
    )
    p.add_argument(
        "--profile",
        metavar="PROFILE",
        choices=["base", "ct", "mr", "sc"],
        default=None,
        help=(
            "force a validation profile instead of auto-selecting from SOP Class UID. "
            "Choices: base, ct, mr, sc"
        ),
    )


def _require_networking() -> bool:
    try:
        import pynetdicom  # noqa: F401

        return True
    except ImportError:
        print(
            "ERROR  The 'networking' extra is required for the receive command.\n"
            "       Install it with:  uv sync --extra networking",
            file=sys.stderr,
        )
        return False


def run(args: argparse.Namespace) -> int:
    if not _require_networking():
        return 1

    from dicom_inspector.networking.config import NetworkConfig
    from dicom_inspector.printer.service import VirtualPrinter, start_printer_scp

    storage_dir = Path(args.storage_dir)
    config = NetworkConfig(
        host=args.host,
        port=args.port,
        ae_title=args.ae_title,
        max_file_size=args.max_file_size * 1024 * 1024,
        storage_quota=args.quota * 1024 * 1024 * 1024,
        storage_directory=storage_dir,
    )

    print("DICOM Receiver active")
    print(f"  Listening on : {args.host}:{args.port}")
    print(f"  AE Title     : {args.ae_title}  (Application Entity Title)")
    print(f"  Mode         : {args.mode}")
    print(f"  Storage dir  : {storage_dir.resolve()}")
    print(f"  Max file size: {args.max_file_size} MB")
    print(f"  Storage quota: {args.quota} GB")
    print("Press Ctrl-C to stop.\n")

    received = 0
    errors = 0

    if args.mode == "printer":
        printer = VirtualPrinter()
        server = start_printer_scp(config, printer)
        print("Printer SCP started. Waiting for Print Management associations...")
        try:
            while True:
                import time

                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
        print("\nSession ended. Print jobs handled by VirtualPrinter.")
        return 0

    # Storage SCP with per-object validation callback
    validate = not args.no_validate
    profile = args.profile

    # Wrap start_storage_scp with a callback that prints per-object info
    received_objects: list[Path] = []

    from dicom_inspector.core import load_dicom_file
    from dicom_inspector.core.models import FileStatus
    from dicom_inspector.networking.storage import store_object
    from dicom_inspector.validation import validate_dataset

    try:
        from io import BytesIO

        from pydicom import dcmwrite
        from pynetdicom import AE, AllStoragePresentationContexts, evt

        def handle_store(event: evt.Event) -> int:
            nonlocal received, errors
            ts = datetime.now().strftime("%H:%M:%S")
            try:
                dataset = event.dataset
                dataset.file_meta = event.file_meta
                buf = BytesIO()
                dcmwrite(buf, dataset, write_like_original=False)
                payload = buf.getvalue()
                stored_path = store_object(payload, config)
                received_objects.append(stored_path)

                sop_class = str(getattr(dataset, "SOPClassUID", "unknown"))
                sop_name = getattr(
                    dataset.file_meta.get("MediaStorageSOPClassUID", None), "name", None
                )
                rows = getattr(dataset, "Rows", "?")
                cols = getattr(dataset, "Columns", "?")
                bits = getattr(dataset, "BitsStored", "?")
                peer = getattr(event, "assoc", None)
                peer_addr = ""
                if peer:
                    requestor = getattr(peer, "requestor", None)
                    if requestor:
                        peer_addr = f"  from {getattr(requestor, 'address', '')}"

                label = sop_name or sop_class
                print(
                    f"[{ts}]  RECEIVED  {label}  {cols}x{rows}  {bits}-bit{peer_addr}"
                )
                received += 1

                if validate:
                    dicom_file = load_dicom_file(stored_path)
                    if (
                        dicom_file.status == FileStatus.VALID
                        and dicom_file.dataset is not None
                    ):
                        report = validate_dataset(dicom_file.dataset, profile=profile)
                        n_err = sum(
                            1 for f in report.findings if f.severity.value == "error"
                        )
                        n_warn = sum(
                            1 for f in report.findings if f.severity.value == "warning"
                        )
                        if report.findings:
                            print(
                                f"             Validation: {report.profile_id} "
                                f"profile — {n_err} error(s), "
                                f"{n_warn} warning(s)"
                            )
                            for finding in report.findings:
                                tag_str = f"  {finding.tag}" if finding.tag else ""
                                print(
                                    f"             {finding.severity.value.upper():<8} "
                                    f"{finding.rule_id:<22} "
                                    f"{finding.message}{tag_str}"
                                )
                        else:
                            print(
                                f"             Validation: {report.profile_id} "
                                "profile — no findings"
                            )

                return 0x0000
            except Exception as exc:  # noqa: BLE001
                errors += 1
                print(f"[{ts}]  ERROR     {exc}", file=sys.stderr)
                return 0xA700  # out of resources

        ae = AE(ae_title=config.ae_title)
        for context in AllStoragePresentationContexts:
            if context.abstract_syntax is not None:
                ae.add_supported_context(
                    context.abstract_syntax, context.transfer_syntax
                )
        server = ae.start_server(
            (config.host, config.port),
            block=False,
            evt_handlers=[(evt.EVT_C_STORE, handle_store)],
        )
        if server is None:
            print("ERROR  Could not start receiver", file=sys.stderr)
            return 1

        try:
            import time

            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()

    except OSError as exc:
        print(f"ERROR  Could not start receiver: {exc}", file=sys.stderr)
        return 1

    print(f"\nSession ended — {received} object(s) received, {errors} error(s).")
    return 0
