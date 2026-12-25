# DICOM Workstation Inspector

A professional Python toolkit for inspecting DICOM files, testing DICOM communication, and troubleshooting imaging-network problems.

> **🚨 Important Notice**: This is **not a medical device**. Not for clinical use, diagnosis, or patient care. Use only for technical testing and education with authorized systems.

## 🚀 Quick Start for Technicians

If you're a technician needing to test DICOM devices, start with our [Quick Start Guide](QUICK_START.md) for simple, step-by-step instructions.

### Basic Installation
```bash
# Install with all features
uv pip install dicom-inspector[networking,imaging]

# Verify installation
dicom-inspector check
```

### Essential Commands
```bash
# Test device connectivity
dicom-inspector echo 192.168.1.100:11112

# Send test image
dicom-inspector send 192.168.1.100:11112 --size 8x10

# Convert image to DICOM
dicom-inspector convert photo.png --out test.dcm

# Inspect DICOM file
dicom-inspector inspect scan.dcm
```

## 📋 What Can You Do?

| Task | Command | For Technicians |
|------|---------|-----------------|
| **Test network connectivity** | `dicom-inspector echo HOST:PORT` | Verify DICOM devices are reachable |
| **Send test images** | `dicom-inspector send HOST:PORT --size 8x10` | Test storage to PACS or printers |
| **Convert images to DICOM** | `dicom-inspector convert image.png` | Create test files from any image |
| **Inspect DICOM files** | `dicom-inspector inspect file.dcm` | Check file contents and validation |
| **Receive test images** | `dicom-inspector receive` | Set up a test receiver for debugging |
| **Test DICOM printers** | `dicom-inspector receive --mode printer` | Simulate printer for testing |

## 🔧 Installation Options

### For Technicians (Recommended)
```bash
# Complete installation with all features
uv pip install dicom-inspector[networking,imaging]

# Verify everything works
dicom-inspector check
```

### For Developers
```bash
# From source repository
make install-dev
uv sync --extra networking --extra imaging

# Run tests
.venv/bin/pytest
```

### Optional Features
- **`[networking]`** - DICOM network communication (echo, send, receive)
- **`[imaging]`** - Image conversion (PNG/JPEG to DICOM)
- **`[gui]`** - Experimental desktop interface (not required for CLI)

## 🛠️ How DICOM Networking Works

DICOM devices communicate in three steps:

1. **Network connection** - Connect to IP address and port (usually 11112)
2. **Association negotiation** - Exchange AE Titles (short names for devices)
3. **Data exchange** - Send images (C-STORE) or test messages (C-ECHO)

### Testing Safely
- **Always get permission** from network administrators
- **Use test data only** - never real patient data
- **Test on isolated networks** when possible
- **Start with C-ECHO** before sending images

## 🔍 Testing Checklist

### Before You Start
1. ✅ Get device IP, port, and AE Title from administrator
2. ✅ Verify network connectivity (`ping IP_ADDRESS`)
3. ✅ Check firewall allows DICOM traffic
4. ✅ Confirm you have permission to test

### Basic Tests
```bash
# 1. Test connectivity
$ dicom-inspector echo 192.168.1.100:11112 --ae-title CT_SCANNER
✅ SUCCESS: C-ECHO completed with status 0x0000

# 2. Send test image
$ dicom-inspector send 192.168.1.100:11112 --size 4x5 --ae-title CT_SCANNER
SENT      synthetic 4x5 inch object → 192.168.1.100:11112  status 0x0000  OK

# 3. Verify on device
Check the device received the test image
```

## 🚨 Troubleshooting Common Issues

### "Could not establish association"
- Check network connectivity
- Verify port is correct and open
- Confirm AE Titles match device configuration
- Check for firewall rules

### "C-ECHO works but C-STORE fails"
- Device may not accept storage requests
- Check supported SOP classes
- Verify transfer syntax compatibility
- Check device storage limits

### "File not sent"
- File must be valid DICOM format
- Check file size limits
- Verify correct file path
- Try `dicom-inspector inspect file.dcm` to check file

### Printer Testing Issues
- DICOM printers use different SOP classes
- Verify printer AE Title and port
- Check print size compatibility
- Some printers require specific print formats

## 📚 Advanced Usage

### Batch Testing
```bash
# Test multiple devices
for device in "192.168.1.100:11112" "192.168.1.101:11112"; do
    echo "Testing $device"
    dicom-inspector echo $device --ae-title PACS_AE
    echo

done
```

### Validation Profiles
```bash
# Check specific DICOM requirements
dicom-inspector inspect scan.dcm --profile ct    # CT images
dicom-inspector inspect scan.dcm --profile mr    # MR images
dicom-inspector inspect scan.dcm --profile sc    # Secondary Capture
```

### Export Reports
```bash
# Create validation reports
dicom-inspector inspect scan.dcm --export html --out report.html
dicom-inspector inspect scan.dcm --export json --out report.json
dicom-inspector inspect scan.dcm --export csv --out report.csv
```

## 📖 Documentation

- **[Quick Start Guide](QUICK_START.md)** - Simple instructions for technicians
- **[Validation Rules](docs/VALIDATION_RULES.md)** - Detailed validation criteria
- **[Security & Privacy](docs/SECURITY_AND_PRIVACY.md)** - Safety guidelines
- **[Architecture](docs/ARCHITECTURE.md)** - Technical design overview
- **[Test Strategy](docs/TEST_STRATEGY.md)** - Testing methodology

## 🧪 Development

```bash
# Setup development environment
make install-dev
uv sync --extra networking --extra imaging

# Run tests
.venv/bin/pytest

# Lint and type check
.venv/bin/ruff check src tests
.venv/bin/mypy src
```

## 📄 License

MIT License - See [LICENSE](LICENSE) for details.

## ⚠️ Disclaimer

This software is **not a medical device** and is **not for clinical use**. It is for technical testing and education only. Always follow your organization's IT policies and obtain proper authorization before testing on hospital networks.

The DICOM standard is maintained by NEMA at [dicomstandard.org](https://www.dicomstandard.org/). This project is not affiliated with or endorsed by NEMA.