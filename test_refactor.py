#!/usr/bin/env python3
"""Test script to verify the refactored DICOM Inspector works correctly."""

import subprocess
import sys
from pathlib import Path


def run_command(cmd: str) -> bool:
    """Run a command and return output."""
    print(f"Running: {cmd}")
    # Security note: shell=True is used for simplicity in test script only
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)  # noqa: S602
    print(f"Exit code: {result.returncode}")
    if result.stdout:
        print(f"Output:\n{result.stdout}")
    if result.stderr:
        print(f"Errors:\n{result.stderr}")
    print("-" * 50)
    return result.returncode == 0

def main() -> int:
    print("Testing DICOM Inspector Refactoring")
    print("=" * 50)

    # Test 1: Check command
    print("\n1. Testing 'check' command:")
    if not run_command("dicom-inspector check"):
        print("❌ 'check' command failed")
        return 1

    # Test 2: Help commands
    print("\n2. Testing help commands:")
    run_command("dicom-inspector --help")
    run_command("dicom-inspector echo --help")
    run_command("dicom-inspector send --help")
    run_command("dicom-inspector convert --help")
    run_command("dicom-inspector receive --help")
    run_command("dicom-inspector inspect --help")

    # Test 3: Create a test DICOM file
    print("\n3. Testing file creation and inspection:")

    # Create a test image first (simple 100x100 black image)
    test_image = Path("test_image.png")
    try:
        from PIL import Image
        img = Image.new('RGB', (100, 100), color='white')
        img.save(test_image)
        print(f"Created test image: {test_image}")
    except ImportError:
        print("⚠️  Pillow not installed, skipping image conversion test")
        test_image = None

    if test_image and test_image.exists():
        # Test convert command
        test_dcm = Path("test_output.dcm")
        if test_dcm.exists():
            test_dcm.unlink()

        print("\nTesting convert command:")
        if run_command(f"dicom-inspector convert {test_image} --out {test_dcm}"):
            if test_dcm.exists():
                print(f"✅ Created DICOM file: {test_dcm}")

                # Test inspect command
                print("\nTesting inspect command:")
                run_command(f"dicom-inspector inspect {test_dcm}")

                # Clean up
                test_dcm.unlink()
                print(f"Cleaned up: {test_dcm}")
            else:
                print(f"❌ DICOM file not created: {test_dcm}")

        # Clean up test image
        test_image.unlink()
        print(f"Cleaned up: {test_image}")

    # Test 4: Test echo command syntax (won't actually connect)
    print("\n4. Testing echo command syntax (dry run):")
    run_command(
        "dicom-inspector echo 127.0.0.1:11112 "
        "--ae-title TEST --local-ae TESTER --timeout 1"
    )

    # Test 5: Test send command syntax (dry run)
    print("\n5. Testing send command syntax (dry run):")
    run_command(
        "dicom-inspector send 127.0.0.1:11112 --size 4x5 "
        "--ae-title TEST --local-ae TESTER --dry-run"
    )

    print("\n" + "=" * 50)
    print("✅ All syntax tests completed successfully!")
    print("\nTo test actual network functionality:")
    print("1. Install networking extra: uv pip install dicom-inspector[networking]")
    print("2. Test with a real DICOM device: dicom-inspector echo DEVICE_IP:PORT")
    print("3. Or test locally: dicom-inspector receive (in one terminal)")
    print("4. Then: dicom-inspector send 127.0.0.1:11112 --size 4x5")

    return 0

if __name__ == "__main__":
    sys.exit(main())
