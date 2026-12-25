"""``echo`` subcommand — test DICOM network connectivity with C-ECHO."""

from __future__ import annotations

import argparse
import sys

from dicom_inspector.networking import NetworkConfig, echo


def add_parser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    p = subparsers.add_parser(
        "echo",
        help="test DICOM network connectivity with C-ECHO",
        description=(
            "Send a DICOM C-ECHO (Verification) request to test if a remote "
            "DICOM service is reachable and responding.\n\n"
            "TARGET must be in the form HOST:PORT, e.g. 192.168.1.5:11112.\n\n"
            "Examples:\n"
            "  dicom-inspector echo 192.168.1.5:11112\n"
            "  dicom-inspector echo 192.168.1.5:11112 --ae-title PACS_AE\n"
            "  dicom-inspector echo 192.168.1.5:11112 --local-ae MY_WORKSTATION\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "target",
        metavar="HOST:PORT",
        help="remote DICOM service address, e.g. 192.168.1.5:11112",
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
        default=5.0,
        metavar="SEC",
        help="connection timeout in seconds (default: 5)",
    )


def _require_networking() -> bool:
    try:
        import pynetdicom  # noqa: F401

        return True
    except ImportError:
        print(
            "ERROR  The 'networking' extra is required for the echo command.\n"
            "       Install it with:  uv sync --extra networking",
            file=sys.stderr,
        )
        return False


def _parse_target(target: str) -> tuple[str, int] | None:
    """Parse HOST:PORT target string."""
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


def run(args: argparse.Namespace) -> int:
    if not _require_networking():
        return 1

    addr = _parse_target(args.target)
    if addr is None:
        return 2
    host, port = addr

    try:
        config = NetworkConfig(
            host=host,
            port=port,
            ae_title=args.local_ae,
            timeout=args.timeout,
        )
    except (TypeError, ValueError) as exc:
        print(f"ERROR  Invalid network option: {exc}", file=sys.stderr)
        return 2

    print(f"Testing connection to {host}:{port}...")
    print(f"  Remote AE Title: {args.ae_title}")
    print(f"  Local AE Title:  {args.local_ae}")
    print(f"  Timeout:         {args.timeout} seconds")
    print()

    result = echo(config, remote_ae_title=args.ae_title)

    if result.success:
        print(f"✅ SUCCESS: C-ECHO completed with status 0x{result.status:04X}")
        print(f"   Message: {result.message}")
        return 0
    else:
        print(f"❌ FAILED: {result.message}")
        if result.status is not None:
            print(f"   Status: 0x{result.status:04X}")
        return 1
