"""``convert`` subcommand — convert a raster image to a DICOM Secondary Capture file."""

from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from numpy.typing import NDArray
    from PIL.Image import Image as PILImage
    from pydicom.dataset import FileDataset

_SUPPORTED_FORMATS = {"PNG", "JPEG", "JPG"}
_GRAYSCALE_MODES = {
    "1",
    "L",
    "LA",
    "La",
    "I",
    "F",
    "I;16",
    "I;16L",
    "I;16B",
    "I;16N",
}
_SIXTEEN_BIT_GRAYSCALE_MODES = {"I;16", "I;16L", "I;16B", "I;16N"}


def add_parser(subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    p = subparsers.add_parser(
        "convert",
        help="convert a PNG or JPEG image to a DICOM Secondary Capture file",
        description=(
            "Convert a raster image (PNG or JPEG) to a valid DICOM Part 10 "
            "Secondary Capture file with correct File Meta Information, pixel "
            "attributes and transfer syntax.\n\n"
            "Use --size to scale the image to a specific print size "
            "(e.g. 8x10 inches). "
            "Use --validate to run validation on the output and print any findings.\n\n"
            "Requires the 'imaging' extra:  uv sync --extra imaging\n\n"
            "Examples:\n"
            "  dicom-inspector convert photo.png\n"
            "  dicom-inspector convert photo.png --out scan.dcm\n"
            "  dicom-inspector convert photo.jpg --size 8x10 --out print_job.dcm\n"
            "  dicom-inspector convert photo.png --grayscale --validate\n"
            "  dicom-inspector convert photo.jpg --size 8x10 --dpi 300 --out hires.dcm"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "image",
        metavar="IMAGE_FILE",
        help="source image file (PNG or JPEG)",
    )
    p.add_argument(
        "--out",
        metavar="FILE",
        help="output DICOM file path (default: <source>.dcm in the same directory)",
    )
    p.add_argument(
        "--size",
        metavar="WxH",
        help=(
            "scale the image to fit this print size in inches, e.g. 8x10. "
            "Aspect ratio is preserved; white padding is added if needed."
        ),
    )
    p.add_argument(
        "--dpi",
        type=int,
        default=150,
        metavar="DPI",
        help="resolution in dots per inch when using --size (default: 150)",
    )
    p.add_argument(
        "--grayscale",
        action="store_true",
        help="convert to grayscale even if the source image is colour",
    )
    p.add_argument(
        "--validate",
        action="store_true",
        help="validate the output DICOM file and print any findings",
    )
    p.add_argument(
        "--patient-name",
        default="SYNTHETIC^TEST",
        metavar="NAME",
        help="Patient Name attribute in the output file (default: SYNTHETIC^TEST)",
    )
    p.add_argument(
        "--patient-id",
        default="SYNTHETIC-0001",
        metavar="ID",
        help="Patient ID attribute in the output file (default: SYNTHETIC-0001)",
    )


def _require_imaging() -> bool:
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print(
            "ERROR  The 'imaging' extra is required for the convert command.\n"
            "       Install it with:  uv sync --extra imaging",
            file=sys.stderr,
        )
        return False
    return True


def _target_dimensions(size: str, dpi: int) -> tuple[int, int] | None:
    """Convert print dimensions in inches to a positive pixel size."""
    parts = size.lower().split("x")
    try:
        if len(parts) != 2 or dpi <= 0:
            raise ValueError
        width_inches, height_inches = (float(part) for part in parts)
        if not all(
            math.isfinite(value) and value > 0
            for value in (width_inches, height_inches)
        ):
            raise ValueError
        width = int(width_inches * dpi)
        height = int(height_inches * dpi)
        if width <= 0 or height <= 0:
            raise ValueError
    except (ValueError, OverflowError):
        return None
    return width, height


def _normalise_image(image: PILImage, *, grayscale: bool) -> PILImage:
    """Return an 8-bit L or RGB copy, flattening any transparency onto white."""
    from PIL import Image

    mode = "L" if grayscale or image.mode in _GRAYSCALE_MODES else "RGB"
    if image.has_transparency_data:
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        flattened = Image.alpha_composite(background, rgba)
        return flattened.convert(mode)
    if mode == "L" and image.mode in _SIXTEEN_BIT_GRAYSCALE_MODES:
        # convert("L") clamps 16-bit samples at 255; rescale the full range
        # instead so bright areas keep their gradation in the 8-bit output.
        lut = [int(value * 255 / 65535 + 0.5) for value in range(65536)]
        return image.convert("I").point(lut, "L")
    return image.convert(mode)


def _fit_to_print(image: PILImage, target: tuple[int, int]) -> PILImage:
    """Resize to fit target pixels, preserving aspect ratio, and centre on white."""
    from PIL import Image, ImageOps

    width, height = target
    resized = ImageOps.contain(image, target, method=Image.Resampling.LANCZOS)
    fill: int | tuple[int, int, int] = 255 if image.mode == "L" else (255, 255, 255)
    canvas = Image.new(image.mode, (width, height), fill)
    offset = ((width - resized.width) // 2, (height - resized.height) // 2)
    canvas.paste(resized, offset)
    resized.close()
    return canvas


def _write_dicom(dataset: FileDataset, out_path: Path) -> None:
    """Write an enforced Part 10 file and atomically replace the destination."""
    from pydicom import dcmwrite

    temp_path: Path | None = None
    try:
        fd, temp_name = tempfile.mkstemp(
            dir=out_path.parent,
            prefix=f".{out_path.name}.",
            suffix=".tmp",
        )
        try:
            os.close(fd)
        except BaseException:
            Path(temp_name).unlink(missing_ok=True)
            raise
        temp_path = Path(temp_name)
        # The default dcmwrite() accepts incomplete meta/VR settings. Enforce
        # the standard and state the encoding so the result is valid Part 10.
        dcmwrite(
            str(temp_path),
            dataset,
            enforce_file_format=True,
            implicit_vr=False,
            little_endian=True,
        )
        os.replace(temp_path, out_path)
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def run(args: argparse.Namespace) -> int:
    if not _require_imaging():
        return 1

    import numpy as np
    from PIL import Image, ImageOps

    from dicom_inspector.factory import make_secondary_capture

    src = Path(args.image)
    if not src.is_file():
        print(f"ERROR  File not found: {src}", file=sys.stderr)
        return 1

    # --out is used literally; no extension is appended.
    out_path = Path(args.out) if args.out else src.with_suffix(".dcm")

    target: tuple[int, int] | None = None
    if args.size is not None:
        target = _target_dimensions(args.size, args.dpi)
        if target is None:
            print(
                f"ERROR  --size must be WxH in inches, e.g. 8x10 — got: {args.size!r}",
                file=sys.stderr,
            )
            return 2

    # Read and decode before creating any output, so --out may equal the source.
    try:
        with Image.open(src) as source:
            fmt = (source.format or "").upper()
            if fmt not in _SUPPORTED_FORMATS:
                print(
                    f"ERROR  Unsupported image format: {fmt or src.suffix}. "
                    "Supported: PNG, JPEG",
                    file=sys.stderr,
                )
                return 2
            source.load()
            oriented = ImageOps.exif_transpose(source)
            try:
                normalised = _normalise_image(oriented, grayscale=args.grayscale)
            finally:
                if oriented is not source:
                    oriented.close()
            try:
                if target is not None:
                    fitted = _fit_to_print(normalised, target)
                    normalised.close()
                    normalised = fitted
                pixels: NDArray[np.uint8] = np.array(normalised, dtype=np.uint8)
            finally:
                normalised.close()
    except Exception as exc:  # noqa: BLE001 - Pillow raises several decode errors
        print(f"ERROR  Could not read image: {exc}", file=sys.stderr)
        return 1

    try:
        ds = make_secondary_capture(pixels)
        ds.PatientName = args.patient_name
        ds.PatientID = args.patient_id
        _write_dicom(ds, out_path)
    except Exception as exc:  # noqa: BLE001 - filesystem/pydicom write errors
        print(f"ERROR  Could not write DICOM file: {exc}", file=sys.stderr)
        return 1

    size_kb = out_path.stat().st_size / 1024
    size_str = f"{size_kb:.0f} KB" if size_kb < 1024 else f"{size_kb / 1024:.1f} MB"
    photometric = "MONOCHROME2" if pixels.ndim == 2 else "RGB"
    h, w = pixels.shape[:2]
    print(
        f"CONVERTED  {src.name}  →  {out_path}  "
        f"({w}x{h}, {photometric}, 8-bit, {size_str})"
    )

    if args.validate:
        from dicom_inspector.core.errors import ValidationError
        from dicom_inspector.validation import Severity, validate_file

        # Validate the written file, not the pre-write in-memory dataset.
        try:
            report = validate_file(out_path, profile="sc")
        except ValidationError as exc:
            print(
                f"\nERROR  Could not validate the output file: {exc.public_message}",
                file=sys.stderr,
            )
            return 1
        counts = report.severity_counts
        errors = counts[Severity.ERROR]
        warnings = counts[Severity.WARNING]
        if report.findings:
            print(
                f"\nValidation ({report.profile_id} profile): "
                f"{errors} error(s), {warnings} warning(s)"
            )
            for finding in report.findings:
                tag_str = f"  {finding.tag}" if finding.tag else ""
                print(
                    f"  {finding.severity.value.upper():<8} {finding.rule_id:<22} "
                    f"{finding.message}{tag_str}"
                )
        else:
            print(f"\nValidation ({report.profile_id} profile): no findings")

    return 0
