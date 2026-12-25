#!/usr/bin/env bash
# DICOM Inspector Installation Script for Technicians
# This script helps install the DICOM network testing tool

set -e

echo "========================================="
echo "DICOM Network Tester Installation"
echo "========================================="
echo ""
echo "This script will install the DICOM Inspector tool for"
echo "testing DICOM devices on hospital networks."
echo ""

# Check Python version
echo "Checking Python version..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is not installed. Please install Python 3.12 or newer."
    echo "   Download from: https://www.python.org/downloads/"
    exit 1
fi

PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
echo "✅ Found Python $PYTHON_VERSION"

if [[ $(python3 -c "import sys; print(sys.version_info >= (3, 12))") != "True" ]]; then
    echo "⚠️  Warning: Python 3.12 or newer is recommended. You have $PYTHON_VERSION"
    read -p "Continue anyway? (y/n): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check for uv (recommended) or pip
echo ""
echo "Checking package manager..."
if command -v uv &> /dev/null; then
    PACKAGE_MANAGER="uv"
    echo "✅ Found uv (recommended)"
elif command -v pip3 &> /dev/null; then
    PACKAGE_MANAGER="pip3"
    echo "✅ Found pip3"
elif command -v pip &> /dev/null; then
    PACKAGE_MANAGER="pip"
    echo "✅ Found pip"
else
    echo "❌ No Python package manager found."
    echo "   Installing uv (recommended)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    source "$HOME/.cargo/env" 2>/dev/null || true
    PACKAGE_MANAGER="uv"
fi

# Installation options
echo ""
echo "Installation Options:"
echo "1) Complete installation (networking + imaging) - RECOMMENDED"
echo "2) Networking only (echo, send, receive commands)"
echo "3) Basic only (inspect command only)"
echo "4) Custom selection"
echo ""

read -p "Select option (1-4): " -n 1 -r
echo

case $REPLY in
    1)
        EXTRAS="[networking,imaging]"
        echo "Installing complete package with networking and imaging..."
        ;;
    2)
        EXTRAS="[networking]"
        echo "Installing with networking support..."
        ;;
    3)
        EXTRAS=""
        echo "Installing basic package..."
        ;;
    4)
        echo ""
        echo "Available extras:"
        echo "  networking - DICOM network commands (echo, send, receive)"
        echo "  imaging    - Image conversion (PNG/JPEG to DICOM)"
        echo "  gui        - Experimental desktop interface"
        echo ""
        read -p "Enter extras (comma-separated, e.g. 'networking,imaging'): " EXTRAS_INPUT
        if [[ -n "$EXTRAS_INPUT" ]]; then
            EXTRAS="[$EXTRAS_INPUT]"
        else
            EXTRAS=""
        fi
        echo "Installing with extras: $EXTRAS"
        ;;
    *)
        echo "❌ Invalid selection"
        exit 1
        ;;
esac

# Install the package
echo ""
echo "Installing dicom-inspector$EXTRAS..."

if [[ "$PACKAGE_MANAGER" == "uv" ]]; then
    uv pip install "dicom-inspector$EXTRAS"
else
    $PACKAGE_MANAGER install "dicom-inspector$EXTRAS"
fi

# Verify installation
echo ""
echo "Verifying installation..."
if command -v dicom-inspector &> /dev/null; then
    echo "✅ dicom-inspector command installed successfully"
    
    # Run check command
    echo ""
    echo "Running system check..."
    dicom-inspector check
    
    echo ""
    echo "========================================="
    echo "✅ Installation Complete!"
    echo "========================================="
    echo ""
    echo "Quick start:"
    echo "  dicom-inspector --help                 # Show all commands"
    echo "  dicom-inspector echo --help            # Help for echo command"
    echo "  dicom-inspector send --help           # Help for send command"
    echo ""
    echo "Test a DICOM device:"
    echo "  dicom-inspector echo 192.168.1.100:11112 --ae-title DEVICE_AE"
    echo ""
    echo "See the Quick Start Guide for more examples:"
    echo "  https://github.com/yourusername/dicom-inspector/blob/main/QUICK_START.md"
    
else
    echo "❌ Installation failed - dicom-inspector command not found"
    exit 1
fi

# Create desktop shortcut (optional)
echo ""
read -p "Create desktop shortcut? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    # Create a simple launcher script
    LAUNCHER="$HOME/Desktop/DICOM-Tester.command"
    cat > "$LAUNCHER" << 'EOF'
#!/usr/bin/env bash
echo "DICOM Network Tester"
echo "===================="
echo ""
echo "Available commands:"
echo "  dicom-inspector echo HOST:PORT      Test device connectivity"
echo "  dicom-inspector send HOST:PORT      Send test image"
echo "  dicom-inspector convert IMAGE       Convert image to DICOM"
echo "  dicom-inspector inspect FILE        Inspect DICOM file"
echo "  dicom-inspector receive             Start test receiver"
echo ""
echo "Type a command or press Enter to exit:"
read -r cmd
if [[ -n "$cmd" ]]; then
    eval "$cmd"
    echo ""
    echo "Press Enter to exit..."
    read -r
fi
EOF
    chmod +x "$LAUNCHER"
    echo "✅ Created launcher: $LAUNCHER"
fi

echo ""
echo "Need help? Run: dicom-inspector --help"
echo "Happy testing! 🩺"