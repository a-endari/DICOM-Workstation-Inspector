# PyPI Publication Guide

This guide explains how to publish the DICOM Inspector to PyPI for public distribution.

## Prerequisites

1. **PyPI Account** - Create at https://pypi.org/account/register/
2. **Test PyPI Account** - Create at https://test.pypi.org/account/register/
3. **API Tokens** - Generate at:
   - Main PyPI: https://pypi.org/manage/account/token/
   - Test PyPI: https://test.pypi.org/manage/account/token/

## Build Configuration

The project is configured for PyPI publication with:

- **Build system**: Hatchling
- **Package name**: `dicom-inspector`
- **Version**: 1.0.0
- **Python requirement**: >=3.12
- **Optional dependencies**: `networking`, `imaging`, `gui`

## Publication Steps

### 1. Prepare for Publication

```bash
# Update version in pyproject.toml if needed
# Update CHANGELOG.md with release notes
# Update README.md if needed

# Run tests to ensure everything works
make install-dev
uv sync --extra networking --extra imaging
.venv/bin/pytest

# Lint and type check
.venv/bin/ruff check src tests
.venv/bin/mypy src
```

### 2. Build Distribution Packages

```bash
# Install build tools
uv pip install build twine

# Build wheel and source distribution
python -m build

# Verify the built packages
ls -la dist/
# Should see:
# - dicom_inspector-1.0.0-py3-none-any.whl
# - dicom_inspector-1.0.0.tar.gz
```

### 3. Test on Test PyPI (Recommended)

```bash
# Upload to Test PyPI
python -m twine upload --repository testpypi dist/*

# Test installation from Test PyPI
uv pip install --index-url https://test.pypi.org/simple/ dicom-inspector[networking,imaging]

# Verify installation
dicom-inspector check
dicom-inspector --help
```

### 4. Publish to PyPI

```bash
# Upload to PyPI
python -m twine upload dist/*

# The package is now publicly available at:
# https://pypi.org/project/dicom-inspector/
```

### 5. Verify Publication

```bash
# Install from PyPI
uv pip install dicom-inspector[networking,imaging]

# Test all commands
dicom-inspector check
dicom-inspector echo --help
dicom-inspector send --help
dicom-inspector convert --help
dicom-inspector receive --help
dicom-inspector inspect --help
```

## Installation Methods for Users

### Basic Installation
```bash
pip install dicom-inspector
```

### Complete Installation (Recommended)
```bash
pip install dicom-inspector[networking,imaging]
```

### With uv (Recommended)
```bash
uv pip install dicom-inspector[networking,imaging]
```

## Version Management

### Bump Version
1. Update `version` in `pyproject.toml`
2. Add new section in `CHANGELOG.md`
3. Commit changes: `git commit -am "Bump version to X.Y.Z"`
4. Tag release: `git tag -a vX.Y.Z -m "Version X.Y.Z"`
5. Push tag: `git push origin vX.Y.Z`

### Version Scheme
- `MAJOR.MINOR.PATCH`
- **MAJOR**: Breaking changes
- **MINOR**: New features, backward compatible
- **PATCH**: Bug fixes, documentation

## Post-Publication Tasks

1. **Update GitHub Releases** - Create release from tag
2. **Update Documentation** - Ensure PyPI links are correct
3. **Announce Release** - Notify users if applicable
4. **Monitor Issues** - Watch for installation problems

## Troubleshooting Publication

### Common Issues

1. **"Package already exists"** - Version already published, bump version
2. **"Invalid distribution"** - Check `pyproject.toml` syntax
3. **"Missing dependencies"** - Verify `dependencies` and `optional-dependencies`
4. **"Authentication failed"** - Check API tokens in `~/.pypirc`

### `.pypirc` Configuration

Create `~/.pypirc` for easier publication:

```ini
[distutils]
index-servers =
    pypi
    testpypi

[pypi]
username = __token__
password = pypi-YourAPITokenHere

[testpypi]
repository = https://test.pypi.org/legacy/
username = __token__
password = pypi-YourTestAPITokenHere
```

## Security Considerations

- Never commit API tokens to repository
- Use `__token__` authentication instead of passwords
- Review package contents before publication
- Test installation on clean environment

## Maintenance

### Regular Updates
- Update dependencies periodically
- Review and fix security vulnerabilities
- Add new features based on user feedback
- Improve documentation

### Deprecation Policy
- Mark deprecated features in release notes
- Provide migration path for breaking changes
- Maintain backward compatibility when possible

## Support

- **Documentation**: README.md and QUICK_START.md
- **Issue Tracker**: GitHub Issues
- **PyPI Page**: https://pypi.org/project/dicom-inspector/

## Legal

- **License**: MIT (see LICENSE file)
- **Trademarks**: DICOM is a trademark of NEMA
- **Disclaimer**: Not a medical device, for testing only