"""Command-line entry point for DICOM Workstation Inspector."""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import logging
import sys
from collections.abc import Sequence
from typing import Final

from dicom_inspector.utils.logging_config import configure_logging

__all__ = ["build_parser", "check_runtime_dependencies", "main"]

_DISTRIBUTION_NAME: Final = "dicom-inspector"
_RUNTIME_DEPENDENCIES: Final = ("numpy", "pydicom")

logger = logging.getLogger("dicom_inspector.cli")


def _package_version() -> str:
    try:
        return importlib.metadata.version(_DISTRIBUTION_NAME)
    except importlib.metadata.PackageNotFoundError:
        from dicom_inspector import __version__

        return __version__


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``dicom-inspector`` command."""
    parser = argparse.ArgumentParser(
        prog="dicom-inspector",
        description=(
            "Inspect, validate and exchange DICOM medical imaging files.\n\n"
            "Commands:\n"
            "  check    verify that runtime dependencies are available\n"
            "  echo     test DICOM network connectivity with C-ECHO\n"
            "  inspect  display metadata, pixel info and validation findings\n"
            "  receive  start a DICOM receiver (Storage SCP or Printer SCP)\n"
            "  send     send DICOM file(s) to a remote receiver\n"
            "  convert  convert a PNG or JPEG image to a DICOM file\n\n"
            "Not a diagnostic medical device. For educational and QA use only."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {_package_version()}",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    # check
    subparsers.add_parser(
        "check",
        help="verify that the runtime dependencies can be imported",
        description=(
            "Verify that the required runtime dependencies (numpy, pydicom) are "
            "importable in the active environment and print their versions.\n\n"
            "Example:\n"
            "  dicom-inspector check"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # inspect, receive, send, convert, echo — each module registers its own parser
    from dicom_inspector.cli import (
        convert_cmd,
        echo_cmd,
        inspect_cmd,
        receive_cmd,
        send_cmd,
    )

    echo_cmd.add_parser(subparsers)
    inspect_cmd.add_parser(subparsers)
    receive_cmd.add_parser(subparsers)
    send_cmd.add_parser(subparsers)
    convert_cmd.add_parser(subparsers)

    return parser


def check_runtime_dependencies() -> tuple[bool, list[str]]:
    """Check that each runtime dependency imports successfully."""
    ok = True
    lines: list[str] = []
    for name in _RUNTIME_DEPENDENCIES:
        try:
            importlib.import_module(name)
            version = importlib.metadata.version(name)
        except (ImportError, importlib.metadata.PackageNotFoundError):
            ok = False
            lines.append(f"{name}: NOT AVAILABLE")
        else:
            lines.append(f"{name} {version}: available")
    return ok, lines


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line application and return its exit status."""
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging()

    if args.command == "check":
        ok, lines = check_runtime_dependencies()
        stream = sys.stdout if ok else sys.stderr
        for line in lines:
            print(line, file=stream)
        logger.info("environment check completed: %s", "ok" if ok else "failed")
        return 0 if ok else 1

    from dicom_inspector.cli import (
        convert_cmd,
        echo_cmd,
        inspect_cmd,
        receive_cmd,
        send_cmd,
    )

    if args.command == "echo":
        return echo_cmd.run(args)
    if args.command == "inspect":
        return inspect_cmd.run(args)
    if args.command == "receive":
        return receive_cmd.run(args)
    if args.command == "send":
        return send_cmd.run(args)
    if args.command == "convert":
        return convert_cmd.run(args)

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
