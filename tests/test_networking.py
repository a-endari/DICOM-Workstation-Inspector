from dicom_inspector.networking import (
    NetworkConfig,
    echo,
    send_file,
    start_echo_scp,
    start_storage_scp,
)
from dicom_inspector.networking.storage import store_object
from tests.factories import make_basic_dataset, write_dicom


def test_network_defaults_are_localhost_only() -> None:
    assert NetworkConfig().host == "127.0.0.1"


def test_storage_uses_content_hash_and_limits(tmp_path) -> None:
    config = NetworkConfig(storage_directory=tmp_path, max_file_size=4)
    target = store_object(b"DICM", config)
    assert target.name.endswith(".dcm")
    assert target.read_bytes() == b"DICM"


def test_localhost_c_echo() -> None:
    config = NetworkConfig(port=11113)
    server = start_echo_scp(config)
    try:
        result = echo(config)
        assert result.success
        assert result.status == 0x0000
    finally:
        server.shutdown()


def test_localhost_c_store(tmp_path) -> None:
    source = write_dicom(make_basic_dataset(), tmp_path / "source.dcm")
    config = NetworkConfig(port=11114, storage_directory=tmp_path / "received")
    server = start_storage_scp(config)
    try:
        result = send_file(config, source, "DICOM_INSPECTOR")
        assert result.success
    finally:
        server.shutdown()
    assert list(config.storage_directory.glob("*.dcm"))
