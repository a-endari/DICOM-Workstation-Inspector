"""Tests for the ``dicom-inspector convert`` CLI subcommand.

All images and identifiers here are synthetic; no patient data is involved.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from pydicom import dcmread
from pydicom.uid import ExplicitVRLittleEndian, SecondaryCaptureImageStorage

from dicom_inspector.main import main
from dicom_inspector.validation import validate_file


@pytest.fixture
def pil() -> Any:
    """Require the optional imaging extra for tests that build raster images."""
    return pytest.importorskip("PIL.Image")


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    rc = main(list(argv))
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _png(path: Path, pixels: np.ndarray) -> Path:
    from PIL import Image

    Image.fromarray(pixels).save(path, format="PNG")
    return path


def test_help_prints_usage_and_exits_without_converting(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "synthetic.png", np.zeros((2, 3, 3), dtype=np.uint8))
    dst = tmp_path / "should_not_exist.dcm"

    with pytest.raises(SystemExit) as excinfo:
        _run(capsys, "convert", "-h", "--out", str(dst), str(src))

    captured = capsys.readouterr()
    assert excinfo.value.code == 0
    assert "usage: dicom-inspector convert" in captured.out
    assert "--patient-name" in captured.out
    assert captured.err == ""
    assert not dst.exists()
    assert list(tmp_path.iterdir()) == [src]


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize(
    ("shape", "photometric"),
    [((5, 7), "MONOCHROME2"), ((5, 7, 3), "RGB")],
)
def test_convert_png_writes_valid_secondary_capture_with_exact_pixels(
    pil: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    shape: tuple[int, ...],
    photometric: str,
) -> None:
    pixels = np.arange(np.prod(shape), dtype=np.uint8).reshape(shape)
    src = _png(tmp_path / "synthetic.png", pixels)
    dst = tmp_path / "scan.dcm"

    rc, out, err = _run(
        capsys,
        "convert",
        "--out",
        str(dst),
        "--patient-name",
        "TEST^PERSON",
        "--patient-id",
        "TEST-0001",
        "--validate",
        str(src),
    )

    assert rc == 0
    assert err == ""
    assert f"CONVERTED  {src.name}" in out
    assert f"({shape[1]}x{shape[0]}, {photometric}, 8-bit," in out
    assert "Validation (sc profile): no findings" in out
    assert dst.read_bytes()[128:132] == b"DICM"

    ds = dcmread(dst)
    assert ds.file_meta.TransferSyntaxUID == ExplicitVRLittleEndian
    assert ds.file_meta.original_encoding == (False, True)
    assert ds.original_encoding == (False, True)
    assert ds.file_meta.MediaStorageSOPClassUID == SecondaryCaptureImageStorage
    assert ds.SOPClassUID == SecondaryCaptureImageStorage
    assert ds.file_meta.MediaStorageSOPInstanceUID == ds.SOPInstanceUID
    assert ds.StudyInstanceUID and ds.SeriesInstanceUID
    assert ds.Modality == "OT"
    assert ds.PatientName == "TEST^PERSON"
    assert ds.PatientID == "TEST-0001"
    assert (ds.Rows, ds.Columns) == shape[:2]
    assert ds.PhotometricInterpretation == photometric
    assert ds.SamplesPerPixel == (1 if pixels.ndim == 2 else 3)
    assert (ds.BitsAllocated, ds.BitsStored, ds.HighBit) == (8, 8, 7)
    assert np.array_equal(ds.pixel_array, pixels)
    assert validate_file(dst, profile="sc").findings == ()


def test_convert_defaults_to_source_directory_and_prints_confirmation(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "picture.png", np.full((3, 4), 100, dtype=np.uint8))

    rc, out, err = _run(capsys, "convert", str(src))

    dst = src.with_suffix(".dcm")
    assert rc == 0
    assert err == ""
    assert f"CONVERTED  {src.name}" in out
    assert str(dst) in out
    assert "(4x3, MONOCHROME2, 8-bit" in out
    assert "Validation" not in out
    assert dst.is_file()
    ds = dcmread(dst)
    assert ds.PatientName == "SYNTHETIC^TEST"
    assert ds.PatientID == "SYNTHETIC-0001"
    assert np.array_equal(ds.pixel_array, np.full((3, 4), 100, dtype=np.uint8))


def test_convert_out_is_a_literal_path_without_added_extension(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2, 3), dtype=np.uint8))
    dst = tmp_path / "file1"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    assert str(dst) in out
    assert dst.is_file()
    assert not (tmp_path / "file1.dcm").exists()
    assert dcmread(dst).file_meta.TransferSyntaxUID == ExplicitVRLittleEndian


def test_convert_jpeg_produces_rgb_secondary_capture(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    src = tmp_path / "synthetic.jpeg"
    pixels = np.zeros((9, 13, 3), dtype=np.uint8)
    pixels[:, :, 0] = 210
    pixels[:, :, 1] = 90
    pixels[:, :, 2] = 30
    Image.fromarray(pixels).save(src, format="JPEG", quality=95)
    dst = tmp_path / "from_jpeg.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), "--validate", str(src))

    assert rc == 0
    assert err == ""
    assert "(13x9, RGB, 8-bit," in out
    assert "Validation (sc profile): no findings" in out
    ds = dcmread(dst)
    assert ds.PhotometricInterpretation == "RGB"
    assert ds.SamplesPerPixel == 3
    assert ds.PlanarConfiguration == 0
    with Image.open(src) as expected_source:
        expected = np.array(expected_source.convert("RGB"))
    assert np.array_equal(ds.pixel_array, expected)
    assert validate_file(dst, profile="sc").findings == ()


def test_convert_grayscale_flag_turns_colour_source_into_monochrome(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    pixels = np.array(
        [[[255, 0, 0], [0, 255, 0]], [[0, 0, 255], [12, 34, 56]]], dtype=np.uint8
    )
    src = _png(tmp_path / "colour.png", pixels)
    dst = tmp_path / "gray.dcm"

    rc, out, err = _run(capsys, "convert", "--grayscale", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    assert "(2x2, MONOCHROME2, 8-bit," in out
    ds = dcmread(dst)
    assert ds.PhotometricInterpretation == "MONOCHROME2"
    assert ds.SamplesPerPixel == 1
    assert "PlanarConfiguration" not in ds
    expected = np.array(Image.fromarray(pixels).convert("L"))
    assert np.array_equal(ds.pixel_array, expected)


def test_convert_flattens_rgba_transparency_onto_white(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    pixels = np.array(
        [[[255, 0, 0, 0], [0, 255, 0, 64]], [[0, 0, 255, 128], [12, 34, 56, 255]]],
        dtype=np.uint8,
    )
    src = _png(tmp_path / "rgba.png", pixels)
    dst = tmp_path / "rgba.dcm"

    rc, _, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    ds = dcmread(dst)
    assert ds.PhotometricInterpretation == "RGB"
    source = Image.fromarray(pixels)
    expected = Image.alpha_composite(
        Image.new("RGBA", source.size, (255, 255, 255, 255)),
        source.convert("RGBA"),
    ).convert("RGB")
    assert np.array_equal(ds.pixel_array, np.array(expected))
    assert tuple(ds.pixel_array[0, 0]) == (255, 255, 255)


def test_convert_flattens_transparent_palette_onto_white(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    source = Image.new("P", (3, 1))
    source.putpalette([255, 0, 0, 0, 255, 0, 10, 20, 30] + [0] * 759)
    source.putdata([0, 1, 2])
    source.info["transparency"] = 1
    src = tmp_path / "palette.png"
    source.save(src, format="PNG")
    dst = tmp_path / "palette.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    assert "(3x1, RGB, 8-bit," in out
    assert dcmread(dst).pixel_array.tolist() == [
        [[255, 0, 0], [255, 255, 255], [10, 20, 30]]
    ]


def test_convert_flattens_grayscale_alpha_and_honours_grayscale_flag(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    source = Image.new("LA", (3, 1))
    source.putdata([(10, 255), (128, 128), (0, 0)])
    src = tmp_path / "gray_alpha.png"
    source.save(src, format="PNG")
    expected = Image.alpha_composite(
        Image.new("RGBA", source.size, (255, 255, 255, 255)), source.convert("RGBA")
    ).convert("L")

    for extra in ([], ["--grayscale"]):
        dst = tmp_path / f"gray_alpha_{len(extra)}.dcm"
        rc, out, err = _run(capsys, "convert", *extra, "--out", str(dst), str(src))
        assert rc == 0
        assert err == ""
        assert "(3x1, MONOCHROME2, 8-bit," in out
        ds = dcmread(dst)
        assert ds.PhotometricInterpretation == "MONOCHROME2"
        assert np.array_equal(ds.pixel_array, np.array(expected))


def test_convert_rescales_16_bit_grayscale_instead_of_clipping(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    samples = np.array([[0, 256, 1000, 32768, 65535]], dtype=np.uint16)
    src = _png(tmp_path / "deep_gray.png", samples)
    with Image.open(src) as source:
        assert source.mode == "I;16"
    dst = tmp_path / "deep_gray.dcm"

    rc, _, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    ds = dcmread(dst)
    assert ds.PhotometricInterpretation == "MONOCHROME2"
    assert ds.BitsAllocated == 8
    assert ds.pixel_array.tolist() == [[0, 1, 4, 128, 255]]


def test_convert_applies_exif_orientation_before_writing(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image, ImageOps

    pixels = np.zeros((4, 8, 3), dtype=np.uint8)
    pixels[:, :4] = (220, 20, 20)
    pixels[:, 4:] = (20, 40, 220)
    source = Image.fromarray(pixels)
    exif = Image.Exif()
    exif[0x0112] = 6  # Rotate 90 degrees clockwise when displayed.
    src = tmp_path / "rotated.jpg"
    source.save(src, format="JPEG", quality=95, exif=exif)
    dst = tmp_path / "rotated.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    assert "(4x8, RGB, 8-bit," in out
    ds = dcmread(dst)
    assert ds.pixel_array.shape == (8, 4, 3)
    expected = Image.open(src)
    try:
        expected_array = np.array(ImageOps.exif_transpose(expected).convert("RGB"))
    finally:
        expected.close()
    assert np.array_equal(ds.pixel_array, expected_array)
    arr = ds.pixel_array
    assert arr[:4, :, 0].mean() > arr[:4, :, 2].mean() + 100  # red at the top
    assert arr[4:, :, 2].mean() > arr[4:, :, 0].mean() + 100  # blue at the bottom


def test_convert_size_fits_image_and_pads_with_white(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A 4x2 RGB solid patch with padding on the top and bottom at 20x30.
    pixels = np.zeros((2, 4, 3), dtype=np.uint8)
    pixels[:, :] = (200, 30, 40)
    src = _png(tmp_path / "wide.png", pixels)
    dst = tmp_path / "print.dcm"

    rc, out, err = _run(
        capsys,
        "convert",
        "--size",
        "2x3",
        "--dpi",
        "10",
        "--out",
        str(dst),
        "--validate",
        str(src),
    )

    assert rc == 0
    assert err == ""
    assert "(20x30, RGB, 8-bit," in out
    assert "Validation (sc profile): no findings" in out
    ds = dcmread(dst)
    assert (ds.Rows, ds.Columns) == (30, 20)
    arr = ds.pixel_array
    assert (arr[:10] == 255).all()
    assert (arr[20:] == 255).all()
    middle = arr[10:20].astype(int)
    assert np.abs(middle - np.array([200, 30, 40])).max() <= 12
    assert validate_file(dst, profile="sc").findings == ()


def test_convert_size_pads_grayscale_with_white(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pixels = np.full((2, 4), 40, dtype=np.uint8)
    src = _png(tmp_path / "wide_gray.png", pixels)
    dst = tmp_path / "print_gray.dcm"

    rc, out, err = _run(
        capsys, "convert", "--size", "2X3", "--dpi", "10", "--out", str(dst), str(src)
    )

    assert rc == 0
    assert err == ""
    assert "(20x30, MONOCHROME2, 8-bit," in out
    arr = dcmread(dst).pixel_array
    assert (arr[:10] == 255).all()
    assert (arr[20:] == 255).all()
    assert arr[10:20, 3:17].min() >= 38
    assert arr[10:20, 3:17].max() <= 42


def test_convert_size_keeps_source_aspect_ratio_with_centered_padding(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 10x10 quartered colour pattern fitted into 60x30: 30x30 result centred
    # with 15 px white bars left and right, not stretched to fill the canvas.
    pixels = np.zeros((10, 10, 3), dtype=np.uint8)
    pixels[:5, :5] = (255, 0, 0)
    pixels[:5, 5:] = (0, 255, 0)
    pixels[5:, :5] = (0, 0, 255)
    pixels[5:, 5:] = (255, 255, 0)
    src = _png(tmp_path / "square.png", pixels)
    dst = tmp_path / "centered.dcm"

    rc, out, err = _run(
        capsys, "convert", "--size", "3x1.5", "--dpi", "20", "--out", str(dst), str(src)
    )

    assert rc == 0
    assert err == ""
    assert "(60x30, RGB, 8-bit," in out
    arr = dcmread(dst).pixel_array
    assert arr.shape == (30, 60, 3)
    assert (arr[:, :15] == 255).all()
    assert (arr[:, 45:] == 255).all()
    centre = arr[:, 15:45]
    assert centre[:15, :15].mean(axis=(0, 1))[0] > 230  # top-left red
    assert centre[:15, 15:].mean(axis=(0, 1))[1] > 230  # top-right green
    assert centre[15:, :15].mean(axis=(0, 1))[2] > 230  # bottom-left blue
    # bottom-right yellow: high red and green, low blue
    assert centre[15:, 15:].mean(axis=(0, 1))[0] > 230
    assert centre[15:, 15:].mean(axis=(0, 1))[2] < 25
    assert centre.shape == (30, 30, 3)


@pytest.mark.parametrize(
    ("size_args", "bad_size"),
    [
        (["--size", ""], ""),
        (["--size", "8"], "8"),
        (["--size", "8x10x2"], "8x10x2"),
        (["--size", "8xx10"], "8xx10"),
        (["--size", "8x10 inches"], "8x10 inches"),
        (["--size", "8xb"], "8xb"),
        (["--size", "0x10"], "0x10"),
        (["--size=-8x10"], "-8x10"),
        (["--size", "nanx10"], "nanx10"),
        (["--size", "infx10"], "infx10"),
        (["--size", "1e308x10"], "1e308x10"),
        (["--size", "8x10", "--dpi", "0"], "8x10"),
        (["--size", "8x10", "--dpi", "-1"], "8x10"),
    ],
)
def test_convert_rejects_invalid_print_size_or_dpi(
    pil: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    size_args: list[str],
    bad_size: str,
) -> None:
    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2), dtype=np.uint8))
    dst = tmp_path / "never.dcm"

    rc, out, err = _run(capsys, "convert", *size_args, "--out", str(dst), str(src))

    assert rc == 2
    assert out == ""
    assert "--size must be WxH in inches" in err
    assert repr(bad_size) in err
    assert not dst.exists()


def test_convert_rejects_unsupported_detected_format_even_with_jpeg_suffix(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from PIL import Image

    src = tmp_path / "really_gif.jpg"
    Image.new("RGB", (4, 4), (1, 2, 3)).save(src, format="GIF")
    dst = tmp_path / "never.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 2
    assert out == ""
    assert "Unsupported image format: GIF" in err
    assert "Supported: PNG, JPEG" in err
    assert not dst.exists()
    assert list(tmp_path.iterdir()) == [src]


def test_convert_without_imaging_extra_explains_dependency_and_writes_nothing(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import sys

    # Simulate a base install where Pillow is absent, even if other tests in
    # this process have already imported it. ``None`` in sys.modules makes
    # Python's import machinery raise ModuleNotFoundError for that package.
    for name in list(sys.modules):
        if name == "PIL" or name.startswith("PIL."):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, "PIL", None)
    src = tmp_path / "synthetic.png"
    src.write_bytes(b"not decoded without the optional dependency")
    dst = tmp_path / "never.dcm"

    rc = main(["convert", "--out", str(dst), "--validate", str(src)])

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "The 'imaging' extra is required for the convert command." in captured.err
    assert "uv sync --extra imaging" in captured.err
    assert not dst.exists()
    assert list(tmp_path.iterdir()) == [src]


def test_convert_missing_input_is_a_read_error(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "missing.png"
    dst = tmp_path / "never.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(missing))

    assert rc == 1
    assert out == ""
    assert f"ERROR  File not found: {missing}" in err
    assert not dst.exists()


def test_convert_corrupt_image_is_a_read_error_without_output(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = tmp_path / "broken.jpg"
    src.write_bytes(b"this is not a JPEG image")
    dst = tmp_path / "never.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 1
    assert out == ""
    assert "ERROR  Could not read image:" in err
    assert not dst.exists()
    assert list(tmp_path.iterdir()) == [src]


def test_convert_existing_directory_as_out_is_a_write_error(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2), dtype=np.uint8))
    dst = tmp_path / "already_a_directory"
    dst.mkdir()

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 1
    assert out == ""
    assert "ERROR  Could not write DICOM file:" in err
    assert dst.is_dir()
    assert sorted(tmp_path.iterdir()) == sorted([src, dst])


def test_convert_output_in_missing_directory_is_a_write_error(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2), dtype=np.uint8))
    dst = tmp_path / "does_not_exist" / "out.dcm"

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 1
    assert out == ""
    assert "ERROR  Could not write DICOM file:" in err
    assert not dst.exists()
    assert list(tmp_path.iterdir()) == [src]


def test_convert_failed_write_preserves_existing_output_and_removes_temp(
    pil: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dicom_inspector.cli import convert_cmd

    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2), dtype=np.uint8))
    dst = tmp_path / "existing.dcm"
    dst.write_bytes(b"previous content")

    def failing_replace(src_path: object, dst_path: object) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr(convert_cmd.os, "replace", failing_replace)

    rc, out, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 1
    assert out == ""
    assert "ERROR  Could not write DICOM file:" in err
    assert "simulated replace failure" in err
    assert dst.read_bytes() == b"previous content"
    assert sorted(tmp_path.iterdir()) == sorted([src, dst])


def test_convert_overwrites_existing_output_with_new_dicom(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "synthetic.png", np.full((2, 2), 77, dtype=np.uint8))
    dst = tmp_path / "existing.dcm"
    dst.write_bytes(b"previous content")

    rc, _, err = _run(capsys, "convert", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    assert dcmread(dst).pixel_array.tolist() == [[77, 77], [77, 77]]
    assert sorted(tmp_path.iterdir()) == sorted([src, dst])


def test_convert_validate_reports_findings_from_written_file(
    pil: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dicom_inspector.validation as validation
    from dicom_inspector.validation import Severity
    from dicom_inspector.validation.models import (
        Finding,
        RequirementType,
        ValidationReport,
    )

    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2), dtype=np.uint8))
    dst = tmp_path / "scan.dcm"
    finding = Finding(
        rule_id="TEST-RULE-001",
        title="Synthetic finding",
        severity=Severity.WARNING,
        requirement=RequirementType.VALUE,
        message="Example warning text.",
        correction=None,
        references=(),
        tag="(0010,0010)",
    )
    report = ValidationReport(
        profile_id="sc", findings=(finding,), evaluated_rule_ids=("TEST-RULE-001",)
    )
    seen: list[Path] = []

    def fake_validate_file(path: Path, profile: str | None = None) -> ValidationReport:
        seen.append(path)
        assert profile == "sc"
        return report

    monkeypatch.setattr(validation, "validate_file", fake_validate_file)

    rc, out, err = _run(capsys, "convert", "--validate", "--out", str(dst), str(src))

    assert rc == 0
    assert err == ""
    assert seen == [dst]
    assert dst.is_file()
    assert "Validation (sc profile): 0 error(s), 1 warning(s)" in out
    assert "WARNING  TEST-RULE-001" in out
    assert "Example warning text." in out
    assert "(0010,0010)" in out


def test_convert_validate_load_failure_is_reported_without_crash(
    pil: Any,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import dicom_inspector.validation as validation
    from dicom_inspector.core.errors import ValidationError

    src = _png(tmp_path / "synthetic.png", np.zeros((2, 2), dtype=np.uint8))
    dst = tmp_path / "scan.dcm"
    original_validate_file = validation.validate_file

    def fake_validate_file(path: Path, profile: str | None = None) -> object:
        assert original_validate_file(path, profile=profile).findings == ()
        raise ValidationError("internal detail", public_message="not_dicom: synthetic")

    monkeypatch.setattr(validation, "validate_file", fake_validate_file)

    rc, out, err = _run(capsys, "convert", "--validate", "--out", str(dst), str(src))

    assert rc == 1
    assert "CONVERTED" in out
    assert "ERROR  Could not validate the output file: not_dicom: synthetic" in err
    assert "internal detail" not in err
    assert dst.is_file()


def test_convert_can_replace_its_own_source_after_loading(
    pil: Any, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    src = _png(tmp_path / "in_place.png", np.full((2, 3), 99, dtype=np.uint8))

    rc, _, err = _run(capsys, "convert", "--out", str(src), str(src))

    assert rc == 0
    assert err == ""
    ds = dcmread(src)
    assert ds.PatientName == "SYNTHETIC^TEST"
    assert ds.pixel_array.tolist() == [[99, 99, 99], [99, 99, 99]]
