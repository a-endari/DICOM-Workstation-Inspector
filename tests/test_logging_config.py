"""Tests for logging configuration and the sensitive-value redaction filter."""

from __future__ import annotations

import logging

import pytest

from dicom_inspector.utils.logging_config import (
    LOG_LEVEL_ENV_VAR,
    SensitiveValueFilter,
    configure_logging,
    get_log_level,
)


def _make_record(message: str, *args: object) -> logging.LogRecord:
    return logging.LogRecord(
        name="dicom_inspector.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=message,
        args=args,
        exc_info=None,
    )


class TestGetLogLevel:
    def test_unset_defaults_to_caller_default(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv(LOG_LEVEL_ENV_VAR, raising=False)
        assert get_log_level() == logging.INFO
        assert get_log_level(default=logging.WARNING) == logging.WARNING

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("DEBUG", logging.DEBUG),
            ("info", logging.INFO),
            (" Warning ", logging.WARNING),
            ("error", logging.ERROR),
            ("CRITICAL", logging.CRITICAL),
        ],
    )
    def test_recognised_level_names(
        self, monkeypatch: pytest.MonkeyPatch, raw: str, expected: int
    ) -> None:
        monkeypatch.setenv(LOG_LEVEL_ENV_VAR, raw)
        assert get_log_level() == expected

    @pytest.mark.parametrize("raw", ["", "verbose", "42", "INFOO"])
    def test_unrecognised_values_fall_back(
        self, monkeypatch: pytest.MonkeyPatch, raw: str
    ) -> None:
        monkeypatch.setenv(LOG_LEVEL_ENV_VAR, raw)
        assert get_log_level(default=logging.ERROR) == logging.ERROR


class TestConfigureLogging:
    def test_attaches_one_handler_with_filter_and_is_idempotent(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(LOG_LEVEL_ENV_VAR, "DEBUG")
        configure_logging()
        configure_logging(level=logging.WARNING)
        app_logger = logging.getLogger("dicom_inspector")
        assert [h.name for h in app_logger.handlers] == [
            "dicom_inspector.utils.logging_config"
        ]
        assert app_logger.level == logging.WARNING
        assert app_logger.propagate is False
        handler = app_logger.handlers[0]
        assert any(isinstance(f, SensitiveValueFilter) for f in handler.filters)

    def test_reads_level_from_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(LOG_LEVEL_ENV_VAR, "error")
        configure_logging()
        assert logging.getLogger("dicom_inspector").level == logging.ERROR

    def test_emits_redacted_messages_to_stderr(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv(LOG_LEVEL_ENV_VAR, "INFO")
        configure_logging()
        logger = logging.getLogger("dicom_inspector.test")
        logger.info("loaded study %s", "1.2.840.10008.1.2.1")
        logger.info("reading %s", "/home/alice/secret-study/file.dcm")
        logger.info("patient name: SYNTHETIC^TEST")
        logger.info("loaded %d files", 3)
        err = capsys.readouterr().err
        assert "1.2.840.10008.1.2.1" not in err
        assert "/home/alice" not in err
        assert "SYNTHETIC^TEST" not in err
        assert err.count("[redacted]") == 3
        assert "loaded 3 files" in err
        assert "dicom_inspector.test" in err

    def test_debug_records_suppressed_at_info(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setenv(LOG_LEVEL_ENV_VAR, "INFO")
        configure_logging()
        logging.getLogger("dicom_inspector.test").debug("hidden detail")
        assert capsys.readouterr().err == ""


class TestSensitiveValueFilter:
    @pytest.mark.parametrize(
        ("message", "secret"),
        [
            ("opened /Users/alice/Documents/report.dcm", "/Users/alice"),
            ("opened C:\\Users\\alice\\report.dcm", "alice"),
            ("opened ~/hidden/study.dcm", "study.dcm"),
            ("study uid=1.2.840.10008.1.2.1", "1.2.840.10008.1.2.1"),
            ("patient id: ZH-998877", "ZH-998877"),
            ("PatientName=DOE^JANE", "DOE^JANE"),
            ("patient_birthdate = 19800101", "19800101"),
        ],
    )
    def test_redacts_sensitive_patterns(self, message: str, secret: str) -> None:
        record = _make_record(message)
        assert SensitiveValueFilter().filter(record) is True
        output = record.getMessage()
        assert secret not in output
        assert "[redacted]" in output

    def test_redacts_rendered_arguments(self) -> None:
        record = _make_record("file %s failed", "/home/alice/secret.dcm")
        assert SensitiveValueFilter().filter(record) is True
        assert "/home/alice" not in record.getMessage()
        assert record.args is None
        # Calling getMessage again after redaction is stable.
        assert record.getMessage() == "file [redacted] failed"

    @pytest.mark.parametrize(
        "message",
        [
            "loaded 12 files in 0.25 seconds",
            "environment check completed: ok",
            "missing tag (0028,0010) Rows",
            "value 3.5 mm",
            "",
        ],
    )
    def test_leaves_ordinary_messages_untouched(self, message: str) -> None:
        record = _make_record(message)
        assert SensitiveValueFilter().filter(record) is True
        assert record.getMessage() == message

    def test_unformattable_record_is_passed_through_without_raising(self) -> None:
        record = _make_record("count %d", "not-a-number")
        assert SensitiveValueFilter().filter(record) is True
