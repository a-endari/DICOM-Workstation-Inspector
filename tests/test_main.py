"""Tests for the ``dicom-inspector`` command-line entry point."""

from __future__ import annotations

import importlib
import importlib.metadata
import subprocess
import sys
from collections.abc import Sequence

import pytest

from dicom_inspector import __version__
from dicom_inspector import main as main_module
from dicom_inspector.main import (
    build_parser,
    check_runtime_dependencies,
    main,
)


class TestVersionAndHelp:
    def test_package_version_is_exposed(self) -> None:
        assert __version__ == "0.1.0"

    def test_version_flag_exits_zero_and_prints_version(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as excinfo:
            main(["--version"])
        assert excinfo.value.code == 0
        out = capsys.readouterr().out
        assert out.strip() == f"dicom-inspector {__version__}"

    def test_help_flag_exits_zero_and_shows_commands(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as excinfo:
            main(["--help"])
        assert excinfo.value.code == 0
        out = capsys.readouterr().out
        assert "usage: dicom-inspector" in out
        assert "check" in out
        assert "Not a diagnostic medical device" in out

    def test_no_arguments_is_a_usage_error(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as excinfo:
            main([])
        assert excinfo.value.code == 2
        err = capsys.readouterr().err
        assert "usage: dicom-inspector" in err
        assert "required: COMMAND" in err

    @pytest.mark.parametrize("command", ["inspect", "validate", "gui", "report"])
    def test_planned_commands_are_not_advertised_yet(
        self, command: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit) as excinfo:
            main([command])
        assert excinfo.value.code == 2
        err = capsys.readouterr().err
        assert "invalid choice" in err


class TestCheckCommand:
    def test_check_reports_available_runtime_dependencies(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(["check"]) == 0
        captured = capsys.readouterr()
        assert "numpy" in captured.out
        assert "pydicom" in captured.out
        assert "available" in captured.out
        assert "NOT AVAILABLE" not in captured.out
        # The log line goes to stderr and carries no sensitive information.
        assert "environment check completed: ok" in captured.err

    def test_check_returns_one_when_a_dependency_is_not_importable(
        self,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        real_import = importlib.import_module

        def fake_import(name: str, package: str | None = None) -> object:
            if name == "pydicom":
                msg = "simulated missing dependency"
                raise ImportError(msg)
            return real_import(name, package)

        monkeypatch.setattr(main_module.importlib, "import_module", fake_import)
        assert main(["check"]) == 1
        captured = capsys.readouterr()
        # A failed check reports the full status on stderr and nothing on stdout.
        assert captured.out == ""
        assert "numpy" in captured.err
        assert "pydicom: NOT AVAILABLE" in captured.err
        assert "environment check completed: failed" in captured.err

    def test_missing_distribution_metadata_is_reported(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def fake_version(name: str) -> str:
            msg = f"No package metadata for {name}"
            raise importlib.metadata.PackageNotFoundError(msg)

        monkeypatch.setattr(main_module.importlib.metadata, "version", fake_version)
        ok, lines = check_runtime_dependencies()
        assert ok is False
        assert len(lines) == 2
        assert all("NOT AVAILABLE" in line for line in lines)

    def test_runtime_check_lists_one_line_per_dependency(self) -> None:
        ok, lines = check_runtime_dependencies()
        assert ok is True
        assert len(lines) == 2
        assert all(line.endswith(": available") for line in lines)

    def test_version_falls_back_to_source_when_not_installed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def fake_version(name: str) -> str:
            raise importlib.metadata.PackageNotFoundError(name)

        monkeypatch.setattr(main_module.importlib.metadata, "version", fake_version)
        assert main_module._package_version() == __version__

    def test_version_uses_installed_distribution_metadata(self) -> None:
        assert main_module._package_version() == "0.1.0"


def test_build_parser_prog_name() -> None:
    assert build_parser().prog == "dicom-inspector"


def test_main_accepts_an_explicit_sequence() -> None:
    argv: Sequence[str] = ["check"]
    assert main(argv) == 0


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (["--version"], f"dicom-inspector {__version__}"),
        (["--help"], "Not a diagnostic medical device"),
    ],
)
def test_module_entry_point_runs_as_a_subprocess(
    arguments: list[str], expected: str
) -> None:
    result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "-m", "dicom_inspector.main", *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0
    assert expected in result.stdout
    assert result.stderr == ""
