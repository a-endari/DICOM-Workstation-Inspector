"""Tests for the deterministic importer, duplicates, progress and cancellation."""

from __future__ import annotations

import threading
from pathlib import Path

from dicom_inspector.core.importer import ImportSummary, import_paths, summarize
from dicom_inspector.core.loader import load_dicom_file
from dicom_inspector.core.models import FileStatus
from tests.factories import (
    make_basic_dataset,
    make_modality_dataset,
    make_rgb_dataset,
    write_dicom,
)


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "set"
    (root / "b").mkdir(parents=True)
    (root / "a").mkdir()
    write_dicom(make_basic_dataset(), root / "a" / "first.dcm")
    write_dicom(make_rgb_dataset(), root / "b" / "second.bin")  # extension-agnostic
    (root / "b" / "notes.txt").write_text("not dicom")
    # duplicate content of first under another path
    (root / "b" / "copy_of_first.dat").write_bytes(
        (root / "a" / "first.dcm").read_bytes()
    )
    return root


def test_import_tree_mixed_inputs_and_counts(tmp_path: Path):
    root = _tree(tmp_path)
    other = write_dicom(make_basic_dataset(), tmp_path / "standalone")
    # standalone shares the synthetic study/series but has a unique SOP UID + pixels
    result = import_paths([root / "b", root / "a", other, tmp_path / "missing.dcm"])
    assert result.cancelled is False
    assert result.scanned_entries == 6
    assert len(result.files) == 6
    statuses = [f.status for f in result.files]
    assert statuses.count(FileStatus.VALID) == 4
    assert statuses.count(FileStatus.NOT_DICOM) == 1
    assert statuses.count(FileStatus.UNREADABLE) == 1
    assert result.valid_count == 4
    assert result.duplicate_count == 1
    assert result.unique_valid_count == 3
    dup = next(f for f in result.files if f.duplicate)
    assert dup.file_name == "copy_of_first.dat"
    assert dup.duplicate_of is not None and dup.duplicate_of.endswith("first.dcm")
    summary = summarize(result)
    assert (
        summary.total,
        summary.valid,
        summary.duplicates,
        summary.invalid,
        summary.cancelled,
    ) == (6, 4, 1, 2, False)


def test_same_content_at_root_and_nested_is_deduplicated_by_hash(tmp_path: Path):
    root = tmp_path / "set"
    root.mkdir()
    first = write_dicom(make_basic_dataset(), root / "z.dcm")
    second = root / "sub" / "a.dcm"
    second.parent.mkdir()
    second.write_bytes(first.read_bytes())
    result = import_paths([root])
    names = [f.file_name for f in result.files]
    assert names == ["sub/a.dcm" if False else "z.dcm", "a.dcm"] or names == [
        "a.dcm",
        "z.dcm",
    ]
    assert result.duplicate_count == 1
    canonical = next(f for f in result.files if not f.duplicate)
    duplicate = next(f for f in result.files if f.duplicate)
    assert duplicate.duplicate_of == str(canonical.path)


def test_progress_reports_incremental_counts(tmp_path: Path):
    root = _tree(tmp_path)
    seen: list[tuple[int, int]] = []
    result = import_paths(root, progress=lambda done, total: seen.append((done, total)))
    assert len(seen) == len(result.files) == 4
    assert seen[0] == (1, 4)
    assert seen[-1] == (4, 4)


def test_cancellation_before_start_and_midway(tmp_path: Path):
    root = _tree(tmp_path)
    cancel = threading.Event()
    cancel.set()
    stopped = import_paths(root, cancel=cancel)
    assert stopped.cancelled is True
    assert stopped.files == ()
    assert stopped.scanned_entries == 4

    cancel = threading.Event()
    calls: list[int] = []

    def on_progress(done: int, total: int) -> None:
        calls.append(done)
        if done == 2:
            cancel.set()

    partial = import_paths(root, cancel=cancel, progress=on_progress)
    assert partial.cancelled is True
    assert len(partial.files) == 2
    assert len(calls) == 2
    assert summarize(partial).cancelled is True


def test_size_limit_applies_per_file(tmp_path: Path):
    small = write_dicom(make_basic_dataset(), tmp_path / "small.dcm")
    root = tmp_path / "batch"
    root.mkdir()
    (root / "large.dcm").write_bytes(small.read_bytes() + b"x" * 10_000)
    import shutil

    shutil.copy(small, root / "small.dcm")
    result = import_paths(root, max_file_size=small.stat().st_size)
    assert [f.status for f in result.files] == [FileStatus.TOO_LARGE, FileStatus.VALID]
    assert result.files[0].file_size_bytes > small.stat().st_size


def test_symlinked_directory_is_not_recursed(tmp_path: Path):
    real = tmp_path / "real"
    real.mkdir()
    write_dicom(make_basic_dataset(), real / "x.dcm")
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    result = import_paths(link)
    # Treated as a single candidate path; pydicom cannot read a directory as a file.
    assert len(result.files) == 1
    assert result.files[0].status is not FileStatus.VALID
    # Real directory still imports normally.
    assert import_paths(real).valid_count == 1


def test_import_empty_directory(tmp_path: Path):
    empty = tmp_path / "empty"
    empty.mkdir()
    result = import_paths(empty)
    assert result.files == ()
    assert result.scanned_entries == 0
    assert summarize(result).total == 0


def test_loaded_duplicate_keeps_dataset_available(tmp_path: Path):
    root = tmp_path / "dup"
    root.mkdir()
    first = write_dicom(make_basic_dataset(), root / "one.dcm")
    second = root / "two.dcm"
    second.write_bytes(first.read_bytes())
    result = import_paths(root)
    duplicate = next(f for f in result.files if f.duplicate)
    assert duplicate.dataset is not None
    assert duplicate.is_valid
    assert load_dicom_file(second).status is FileStatus.VALID


def test_big_endian_and_modalities_import_extension_agnostically(
    tmp_path: Path,
) -> None:
    from pydicom.uid import ExplicitVRBigEndian

    root = tmp_path / "scan"
    (root / "nested").mkdir(parents=True)
    write_dicom(
        make_modality_dataset(modality="MR", transfer_syntax=str(ExplicitVRBigEndian)),
        root / "nested" / "mr_big_endian.dat",
    )
    write_dicom(make_modality_dataset(modality="CT"), root / "ct_slice")
    result = import_paths(root)
    assert summarize(result) == ImportSummary(
        total=2, valid=2, duplicates=0, invalid=0, cancelled=False
    )
    by_name = {Path(f.file_name).name: f for f in result.files}
    assert by_name["mr_big_endian.dat"].transfer_syntax_name == "Explicit VR Big Endian"
    assert {
        next(e.value for e in f.elements if e.keyword == "Modality")
        for f in result.files
    } == {"CT", "MR"}
