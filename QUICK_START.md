# DICOM Network Tester

A simple command-line tool for testing DICOM devices on hospital networks. Perfect for technicians who need to verify DICOM connectivity, test printers, and convert images to DICOM format.

> **⚠️ Important**: This is a testing tool, not a medical device. Use it only on authorized systems with permission from network administrators.

## Quick Start

### 1. Installation

```bash
# Install with pip
pip install dicom-inspector[networking,imaging]

# Or with uv (recommended)
uv pip install dicom-inspector[networking,imaging]
```

### 2. Basic Commands

```bash
# Check if tool is ready
dicom-inspector check

# Get help
dicom-inspector --help
dicom-inspector echo --help
dicom-inspector send --help
```

## Common Tasks for Technicians

### 🔍 Test Network Connectivity

```bash
# Test if a DICOM device is reachable
dicom-inspector echo 192.168.1.100:11112

# Test with specific AE Titles
dicom-inspector echo 192.168.1.100:11112 --ae-title PACS_AE --local-ae MY_WORKSTATION
```

**What you'll see:**
- ✅ `SUCCESS: C-ECHO completed` - Device is reachable
- ❌ `FAILED: ...` - Check network, firewall, or AE Title settings

### 📤 Send Test Images

```bash
# Send a test pattern (no file needed)
dicom-inspector send 192.168.1.100:11112 --size 8x10

# Send a real DICOM file
dicom-inspector send 192.168.1.100:11112 patient_scan.dcm

# Send to a DICOM printer
dicom-inspector send 192.168.1.200:11113 --size 8x10 --ae-title PRINTER_AE
```

### 🖨️ Test DICOM Printers

```bash
# Start a test receiver to check what printers send
dicom-inspector receive --mode printer --port 11113

# Then from another device, send to this receiver
dicom-inspector send 127.0.0.1:11113 --size 8x10
```

### 📸 Convert Images to DICOM

```bash
# Convert a PNG/JPEG to DICOM
dicom-inspector convert photo.png --out test.dcm

# Convert for printing (8x10 inches, 150 DPI)
dicom-inspector convert photo.jpg --size 8x10 --out print_job.dcm

# Convert to grayscale
dicom-inspector convert photo.png --grayscale --out grayscale.dcm
```

### 📋 Inspect DICOM Files

```bash
# See basic file information
dicom-inspector inspect scan.dcm

# See all metadata (careful with patient data!)
dicom-inspector inspect scan.dcm --tags

# Check for validation issues
dicom-inspector inspect scan.dcm --profile ct
```

## Step-by-Step Testing Guide

### Testing a New DICOM Device

1. **Get the device settings** from the administrator:
   - IP address and port (e.g., `192.168.1.100:11112`)
   - AE Title (e.g., `CT_SCANNER`)
   - Any special requirements

2. **Test connectivity**:
   ```bash
   dicom-inspector echo 192.168.1.100:11112 --ae-title CT_SCANNER
   ```

3. **If echo works, test sending**:
   ```bash
   dicom-inspector send 192.168.1.100:11112 --size 4x5 --ae-title CT_SCANNER
   ```

4. **Check the device** to confirm it received the test image.

### Testing a DICOM Printer

1. **Get printer settings**:
   - IP, port, and AE Title
   - Supported print sizes

2. **Test with standard size**:
   ```bash
   dicom-inspector send 192.168.1.200:11113 --size 8x10 --ae-title FILM_PRINTER
   ```

3. **Or convert an image**:
   ```bash
   dicom-inspector convert xray.png --size 14x17 --out film.dcm
   dicom-inspector send 192.168.1.200:11113 film.dcm --ae-title FILM_PRINTER
   ```

## Troubleshooting

### Common Issues

| Problem | What to check |
|---------|---------------|
| "Could not establish association" | • Network connectivity<br>• Firewall settings<br>• Correct port<br>• AE Title matches device configuration |
| "C-ECHO works but C-STORE fails" | • Device accepts storage requests<br>• Supported SOP classes<br>• Transfer syntax compatibility |
| "File not sent" | • File is valid DICOM<br>• File size within limits<br>• Correct file path |
| "Cannot convert image" | • Image is PNG or JPEG<br>• File is not corrupted<br>• Sufficient disk space |

### Network Checklist

1. ✅ Can you ping the device? `ping 192.168.1.100`
2. ✅ Is the port open? `telnet 192.168.1.100 11112` (or use `nc`)
3. ✅ Are AE Titles correct? (Case-sensitive, 1-16 characters)
4. ✅ Any firewall rules blocking DICOM traffic?
5. ✅ Is the DICOM service running on the device?

## Safety First

- **Always get permission** before testing on hospital networks
- **Use test data only** - never use real patient data for testing
- **Test on isolated networks** when possible
- **Document your tests** for future reference

## Advanced Features

### Batch Testing
```bash
# Test multiple devices
for device in 192.168.1.100:11112 192.168.1.101:11112 192.168.1.102:11112; do
    echo "Testing $device"
    dicom-inspector echo $device --ae-title PACS_AE
done
```

### Validation Profiles
```bash
# Check CT-specific requirements
dicom-inspector inspect ct_scan.dcm --profile ct

# Check MR-specific requirements  
dicom-inspector inspect mr_scan.dcm --profile mr

# Check Secondary Capture
dicom-inspector inspect test.dcm --profile sc
```

### Export Reports
```bash
# Create HTML validation report
dicom-inspector inspect scan.dcm --export html --out report.html

# Create JSON report for automation
dicom-inspector inspect scan.dcm --export json --out report.json
```

## Need Help?

```bash
# Detailed help for any command
dicom-inspector echo --help
dicom-inspector send --help
dicom-inspector convert --help
dicom-inspector receive --help
dicom-inspector inspect --help
```

## Installation Details

### Full Installation
```bash
# Install all features
uv pip install dicom-inspector[networking,imaging]

# Or with pip
pip install dicom-inspector[networking,imaging]
```

### Minimal Installation
```bash
# Basic DICOM inspection only
uv pip install dicom-inspector

# Add networking later
uv pip install dicom-inspector[networking]
```

### Requirements
- Python 3.12 or newer
- Windows, macOS, or Linux
- Network access to DICOM devices

---

**Remember**: This tool helps verify technical connectivity. It doesn't guarantee clinical functionality or replace vendor support. Always follow your hospital's IT policies and procedures.