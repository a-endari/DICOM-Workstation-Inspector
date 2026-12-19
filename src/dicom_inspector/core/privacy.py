"""Privacy classification of DICOM attributes and masking helpers.

Classification is a deterministic lookup on numeric tags using the standard
DICOM dictionary keywords. It drives masking in the UI; it is not a claim that
every identifying attribute can be recognised. Free text, burned-in pixel
annotations and private tags in particular can contain identifiers.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

__all__ = [
    "DIRECT_IDENTIFIER_TAGS",
    "MASK",
    "QUASI_IDENTIFIER_TAGS",
    "Sensitivity",
    "classify_tag",
    "mask_value",
]


class Sensitivity(StrEnum):
    """How revealing an attribute value is."""

    DIRECT_IDENTIFIER = "direct_identifier"
    QUASI_IDENTIFIER = "quasi_identifier"
    STANDARD = "standard"
    PRIVATE = "private"


MASK: Final = "[masked]"

# Direct identifiers: names, IDs, dates of birth, contact details, account and
# insurance numbers. Kept deliberately broad.
DIRECT_IDENTIFIER_TAGS: Final[frozenset[str]] = frozenset(
    {
        "PatientName",
        "PatientID",
        "OtherPatientIDsSequence",
        "PatientBirthName",
        "PatientInsurancePlanCodeSequence",
        "InsurancePlanIdentification",
        "IssuerOfPatientID",
        "OtherPatientIDs",
        "OtherPatientNames",
        "PatientBirthDate",
        "PatientBirthTime",
        "PatientBirthDateInAlternativeCalendar",
        "PatientAlternativeCalendar",
        "PatientAddress",
        "PatientTelephoneNumbers",
        "PatientMotherBirthName",
        "MedicalRecordLocator",
        "ResponsiblePerson",
        "ResponsibleOrganization",
        "MilitaryRank",
        "BranchOfService",
        "CountryOfResidence",
        "RegionOfResidence",
        "ReferencedPatientPhotoSequence",
        "ReferencedPatientSequence",
        "PatientComments",
        "ClinicalTrialSubjectID",
        "ClinicalTrialSubjectReadingID",
        "StudyID",
        "AccessionNumber",
        "RequestedProcedureID",
        "ScheduledProcedureStepID",
        "PerformedProcedureStepID",
        "FillerOrderNumberImagingServiceRequest",
        "PlacerOrderNumberImagingServiceRequest",
        "AdmissionID",
        "DeviceSerialNumber",
        "StationName",
        "PlateID",
        "CreatorVersionUID",
        "FillerOrderNumberProcedure",
        "PlacerOrderNumberProcedure",
        "OrderEntererLocation",
        "OrderCallbackPhoneNumber",
        "OrderCallbackTelecomNumber",
        "StudyInstanceUID",
        "SeriesInstanceUID",
        "SOPInstanceUID",
        "FrameOfReferenceUID",
    }
)

# Quasi-identifiers: dates, times, demographics, institution and other context
# that can help re-identify when combined.
QUASI_IDENTIFIER_TAGS: Final[frozenset[str]] = frozenset(
    {
        "PatientAge",
        "PatientSex",
        "PatientSize",
        "PatientWeight",
        "PatientOrientation",
        "EthnicGroup",
        "PatientSpeciesDescription",
        "PatientBreedDescription",
        "StudyDate",
        "StudyTime",
        "SeriesDate",
        "SeriesTime",
        "AcquisitionDate",
        "AcquisitionTime",
        "AcquisitionDateTime",
        "ContentDate",
        "ContentTime",
        "InstanceCreationDate",
        "InstanceCreationTime",
        "InstanceCoercionDateTime",
        "PerformedProcedureStepStartDate",
        "PerformedProcedureStepStartTime",
        "InstitutionName",
        "InstitutionAddress",
        "InstitutionalDepartmentName",
        "InstitutionalDepartmentTypeCodeSequence",
        "ManufacturerModelName",
        "OperatorsName",
        "PerformingPhysicianName",
        "ReferringPhysicianName",
        "NameOfPhysiciansReadingStudy",
        "RequestingPhysician",
        "PhysiciansOfRecord",
        "ScheduledPerformingPhysicianName",
        "StudyDescription",
        "SeriesDescription",
        "ProtocolName",
        "BodyPartExamined",
        "AdditionalPatientHistory",
        "PatientState",
        "Occupation",
        "OtherPatientDates",
        "ClinicalTrialTimePointID",
        "ClinicalTrialCoordinatingCenterName",
        "ClinicalTrialSiteID",
        "ClinicalTrialSiteName",
        "ClinicalTrialSponsorName",
    }
)


def classify_tag(tag_number: int, keyword: str = "") -> Sensitivity:
    """Classify a tag into a sensitivity class.

    Private tags (odd group numbers) and unknown keywords are always treated
    as private/unknown content, which masks their value.
    """
    group = tag_number >> 16
    if group % 2 == 1 or not keyword:
        return Sensitivity.PRIVATE
    if keyword in DIRECT_IDENTIFIER_TAGS:
        return Sensitivity.DIRECT_IDENTIFIER
    if keyword in QUASI_IDENTIFIER_TAGS:
        return Sensitivity.QUASI_IDENTIFIER
    return Sensitivity.STANDARD


def mask_value(value: str, sensitivity: Sensitivity) -> str:
    """Return only non-sensitive values; direct, quasi and private are masked.

    Private content is never displayed by this helper because its meaning is
    unknown and vendors may store identifiers there.
    """
    if sensitivity is Sensitivity.STANDARD:
        return value
    return MASK
