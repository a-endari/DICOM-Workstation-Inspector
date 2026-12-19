# Validation rules and limitations (Phase 3)

Validation is **headless** and standards-traceable. It never reports a blanket
"compliant" verdict: a report is only the findings produced by the selected,
implemented rules. The provenance edition is **DICOM PS3.3, PS3.5, PS3.6 and
PS3.10 2026e**, checked on 2026-12-19. URLs and clause/table numbers for every
rule live in `src/dicom_inspector/validation/standards.py`, and each
`Finding` repeats the references it used.

## Use

```python
from dicom_inspector.validation import validate_file

report = validate_file("synthetic.dcm")        # auto-selects ct/mr/sc by SOP Class UID
print(report.profile_id, report.severity_counts)
for finding in report.findings:
    print(finding.rule_id, finding.tag, finding.message, finding.correction)
    print(finding.references[0].part, finding.references[0].section)
```

`validate_dataset(dataset, profile=None)` validates an in-memory pydicom
`Dataset`; `validate_file(path)` loads it with the Phase 2 loader and raises
`ValidationError` (value-free public message) if the file is not a valid Part
10 data set. `profile=None` auto-selects `ct`, `mr` or `sc` from the Data Set
SOP Class UID, otherwise falls back to `base`. Explicit profile IDs are `ct`
(CT Image Storage 1.2.840.10008.5.1.4.1.1.2), `mr` (MR Image Storage
1.2.840.10008.5.1.4.1.1.4), `sc` (Secondary Capture Image Storage
1.2.840.10008.5.1.4.1.1.7) and `base`. Individual rules can be restricted with
`enabled_rules=[...]` and removed with `disabled_rules=[...]`. Unknown or
inapplicable IDs raise `ConfigurationError`. `report.evaluated_rule_ids`
records what ran, and `report.disabled_rule_ids` records exclusions.

**Type 3 (optional) absence is never a finding.** Type 2 attributes are
reported only when absent; a present zero-length Value is allowed. Type 1
must be present and non-empty. Conditional rules explicitly test their
predicate and only then require presence (1C: also non-empty; 2C: may be
empty). Findings contain rule ID, severity, requirement type, explanation,
correction, tag, and provenance, but never copy attribute values (so patient
identifiers cannot leak through findings). Rule exceptions are isolated and
become an `error`/`internal` finding with only the exception class name; the
rule is not treated as passed.

## Base profile (19 rules, included in every IOD profile)

| Rule ID | Check | Principal source |
|---|---|---|
| `BASE-FILE-META-001` | Type 1 File Meta attributes present/non-empty: Group Length, Version, Media Storage SOP Class/Instance, Transfer Syntax, Implementation Class UID | PS3.10 §7.1 Table 7.1-1 |
| `BASE-FILE-META-002` | two-byte version with first byte 00H and bit 0 of second byte set (other bits not checked) | PS3.10 Table 7.1-1 |
| `BASE-FILE-META-003` | meta encoded Explicit VR Little Endian and no UN VR | PS3.10 §7.1 |
| `BASE-FILE-META-004` | Group Length equals encoded bytes after its Value through the last Group 2 element | PS3.10 Table 7.1-1 |
| `BASE-FILE-META-005` | (0002,0100)/(0002,0102) creator/private information pair | PS3.10 Table 7.1-1 |
| `BASE-FILE-META-006` | Media Storage SOP Class/Instance match Data Set SOP Class/Instance | PS3.10 §7.1 |
| `BASE-TRANSFER-SYNTAX-001` | Transfer Syntax UID is registered (warning) | PS3.10 Table 7.1-1, PS3.6 |
| `BASE-TRANSFER-SYNTAX-002` | Data Set byte order and implicit/explicit mode agree with Transfer Syntax UID | PS3.10 §7.1, PS3.5 |
| `BASE-GROUP-0002-001` | no Group 0002 element outside File Meta | PS3.10 §7.1 |
| `BASE-VR-001` | explicit encoded VR matches a VR permitted by the PS3.6 dictionary | PS3.5 §6.2, PS3.6 |
| `BASE-UID-001` | UI values: only digits and dots, non-empty components without leading zero except `0`, max 64 bytes | PS3.5 §9.1 and Table 6.2-1 |
| `BASE-DA-001` | DA is exactly 8 ASCII digits and a real Gregorian date | PS3.5 Table 6.2-1 |
| `BASE-TM-001` | HH, HHMM or HHMMSS, optional 1-6 fractional digits, valid ranges; SPACE only as trailing padding | PS3.5 Table 6.2-1 |
| `BASE-DT-001` | valid Gregorian YYYYMMDDHHMMSS.FFFFFF with only trailing null components, optional offset with valid range/sign; `-0000` rejected | PS3.5 Table 6.2-1 |
| `BASE-PIXEL-001` | Rows/Columns, when present, positive | PS3.3 C.7.6.3.3 Table C.7-11c |
| `BASE-PIXEL-002` | Bits Allocated 1 or multiple of 8; 1 ≤ Bits Stored ≤ Bits Allocated; High Bit = Bits Stored − 1 | PS3.3 C.7.6.3.3 |
| `BASE-PIXEL-003` | Pixel Representation is 0 or 1 | PS3.3 C.7.6.3.3 |
| `BASE-PIXEL-004` | defined mono/palette photometric values require 1 sample, defined colour values require 3 | PS3.3 C.7.6.3.1.2 |
| `BASE-PIXEL-005` | Planar Configuration required iff Samples per Pixel > 1, absent for 1, 0/1 only; YBR_FULL_422 etc. require 0 | PS3.3 C.7.6.3.1.3 |

`BASE-VR-001` checks explicit VR bytes (implicit VR has no encoded VR and is
skipped); it does not replace a byte-level parser for every PS3.5 rule.
`BASE-UID-001` validates UI values including File Meta. `BASE-DA/TM/DT` scan
nested sequence elements too (depth 32, at most 500 items per sequence).

## IOD profiles

All three include the base profile and these shared mandatory-module rules:

- `IOD-COMMON-001` Type 1 common to all supported image IODs: SOP Class UID,
  SOP Instance UID, Study/Series Instance UID, Modality, Samples per Pixel,
  Photometric Interpretation, Rows, Columns, Bits Allocated, Bits Stored, High
  Bit, Pixel Representation.
- `IOD-COMMON-002` Type 2 common: Patient's Name/ID/Birth Date/Sex, Study
  Date/Time, Referring Physician's Name, Study ID, Accession Number, Series
  Number, Instance Number. All must be present; empty is allowed.
- `IOD-COMMON-003` Type 1C Pixel Data: required unless Pixel Data Provider URL
  (0028,7FE0) is present.

`ct` (CT Image IOD Table A.3-1, CT Image Module C.8.2.1)

- `CT-IMAGE-001` Type 1: Image Type, Frame of Reference UID, Pixel Spacing,
  Image Orientation (Patient), Image Position (Patient), Rescale Intercept,
  Rescale Slope.
- `CT-IMAGE-002` Type 2: Manufacturer, Position Reference Indicator, Slice
  Thickness, KVP, Acquisition Number (present, may be empty).
- `CT-IMAGE-003` enumerations: Samples per Pixel 1, Photometric MONOCHROME1/2,
  Bits Allocated 16, Bits Stored 12–16.
- `CT-IMAGE-004` Image Type Value 4 must be present when Multi-energy CT
  Acquisition (0018,9361) is YES. It does not enforce the multi-energy
  Image Type defined term list (Defined Terms are not exclusive values).

`mr` (MR Image IOD Table A.4-1, MR Image Module C.8.3.1)

- `MR-IMAGE-001` Type 1: Image Type, Frame of Reference UID, Pixel Spacing,
  Image Orientation/Position (Patient), Scanning Sequence, Sequence Variant.
- `MR-IMAGE-002` Type 2: Manufacturer, Position Reference Indicator, Slice
  Thickness, Scan Options, MR Acquisition Type, Echo Time, Echo Train Length.
- `MR-IMAGE-003` enumerations: Samples per Pixel 1, Photometric MONOCHROME1/2,
  Bits Allocated 16, Scanning Sequence values SE/IR/GR/EP/RM, MR Acquisition
  Type 2D/3D.
- `MR-IMAGE-004` Type 2C predicates (attribute may be empty but must be
  present when true):
  - Repetition Time if Sequence Variant includes `SK` **or** Scanning Sequence
    is not EP. A multi-valued sequence is "EP" only when its value is exactly
    `EP`.
  - Inversion Time if Scanning Sequence includes `IR`.
  - Trigger Time if Scan Options include `CG` or `PPG` (the heart-gating
    examples named in the table; other future terms cannot be inferred).

`sc` (plain Secondary Capture Image Storage, Table A.8-1)

- `SC-IMAGE-001` Conversion Type (SC Equipment C.8.6.1) is Type 1.
- `SC-IMAGE-002` Frame of Reference UID is Type 1C: required when Image
  Position (Patient) **or** Image Orientation (Patient) is present.
- `SC-IMAGE-003` Position Reference Indicator is Type 2C under the same
  condition. Presence of the two image-plane attributes triggers the module;
  their values are not checked.

## Explicit scope and limitations

This is a deliberately partial, high-confidence validation subset. A report
with no findings means **only** "no findings from the enabled rules"; it is
not a DICOM conformance certificate, not a clinical verdict, and not a
substitute for the full standard or a conformance-testing tool.

- No full IOD conformance: optional modules, most Type 1C/2C conditions,
  sequence contents/cardinality/VM, character-set decoding, value-range
  errors beyond the checks listed, and enhanced/multi-frame IODs are not
  covered. Conditional modules that need deeper context (contrast/bolus,
  synchronization, multi-energy, device/specimen, etc.) are not implemented.
- The CT profile does not enforce Rescale Type's self-referential 1C
  condition, the Type 3/optional modules, CT Image Type Value 3 defined terms,
  or Single-Frame CT Series (which is only for the `.1.1.2.3` SOP Class, not
  plain CT Image Storage). The MR Trigger Time check is limited to the named
  CG/PPG terms. SC Conversion Type's defined-term vocabulary is not asserted;
  only its Type 1 presence is.
- Pixel Data length, transfer-syntax compressed frame structure, encapsulated
  fragments, pixel decoding and truncation inside deferred pixel values are
  Phase 4 concerns. This profile does not read Pixel Data to validate it.
- Validation is semantic on the pydicom dataset. Where pydicom still has the
  raw element, UID/DA/TM/DT and explicit VR checks inspect raw bytes;
  programmatically built or previously converted values may have been
  normalised by pydicom, so pydicom's normalisation can hide malformed input.
  File Meta Group Length is checked by re-encoding parsed meta in the required
  encoding; raw byte padding/ordering issues that pydicom normalises are not
  exhaustively audited. There is no independent full byte-level DICOM parser.
- Auto-selection is by exact SOP Class UID. Asking for an explicit profile on
  a dataset of another SOP Class is the caller's choice; the engine does not
  silently claim that profile applies. Unsupported SOP Classes run `base`
  only and `profile_id == "base"` in the report.

Tests: `tests/test_validation.py` has 140 cases covering clean synthetic
CT/MR/SC instances, every grouped mandatory attribute, empty Type 2 values,
Type 3 absence, every conditional true/false branch, lexical boundaries,
profile auto-selection, allow/deny configuration, deterministic ordering and
rule isolation.
