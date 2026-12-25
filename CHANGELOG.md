# Changelog

All notable changes to the DICOM Inspector project will be documented in this file.

## [1.0.0] - 2024-01-01

### Added
- **New `echo` CLI command** for testing DICOM network connectivity
- **Quick Start Guide** (`QUICK_START.md`) for junior technicians
- **Simplified installation script** (`install.sh`) for easy setup
- **Enhanced error messages** with clear instructions for technicians
- **Better command-line help** with practical examples
- **Troubleshooting section** in documentation

### Changed
- **Refactored documentation** to focus on technician needs
- **Simplified README** with clear, actionable instructions
- **Updated pyproject.toml** for PyPI publication readiness
- **Improved command descriptions** with real-world examples
- **Enhanced user interface** with emoji and clear formatting

### Fixed
- **Missing echo command** - Now available as `dicom-inspector echo`
- **Complex documentation** - Simplified for non-technical users
- **Installation complexity** - Added one-click installation script

### Removed
- **Excessive technical jargon** from main documentation
- **Complex architectural details** from quick start guide
- **Unnecessary verbosity** in command help texts

## [0.1.0] - Initial Release

### Features
- `inspect` command for DICOM file analysis
- `send` command for DICOM network transmission
- `receive` command for DICOM server functionality
- `convert` command for image to DICOM conversion
- Validation engine with CT/MR/SC profiles
- Network testing with pynetdicom integration
- Experimental printer receiver mode

### Technical Foundation
- Python 3.12+ compatibility
- Modular architecture with clear separation
- Type hints and comprehensive testing
- Security and privacy considerations
- Cross-platform support (Windows, macOS, Linux)