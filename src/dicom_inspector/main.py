"""Command-line entry point for DICOM Workstation Inspector.

Only commands that actually work are advertised. Phase 1 provides
``--version`` and the ``check`` environment diagnostic; inspection, validation,
reporting and GUI commands arrive in later phases.
"""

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
    """Return the installed distribution version, falling back to the source version."""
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
            "Inspect, validate and report on DICOM medical imaging files "
            "for technical and quality-assurance purposes. "
            "Not a diagnostic medical device."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {_package_version()}",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
    subparsers.add_parser(
        "check",
        help="verify that the runtime dependencies can be imported",
        description=(
            "Verify that the required runtime dependencies are importable in "
            "the active environment and print their versions."
        ),
    )
    return parser


def check_runtime_dependencies() -> tuple[bool, list[str]]:
    """Check that each runtime dependency imports successfully.

    Returns:
        A tuple ``(ok, lines)`` where ``ok`` is true only if every dependency
        imported, and ``lines`` holds one human-readable status line per
        dependency. Lines contain package names and versions only.
    """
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

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
