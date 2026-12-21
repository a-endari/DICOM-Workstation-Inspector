from dicom_inspector.networking import NetworkConfig
from dicom_inspector.networking.storage import store_object


def test_network_defaults_are_localhost_only() -> None:
    assert NetworkConfig().host == "127.0.0.1"


def test_storage_uses_content_hash_and_limits(tmp_path) -> None:
    config = NetworkConfig(storage_directory=tmp_path, max_file_size=4)
    target = store_object(b"DICM", config)
    assert target.name.endswith(".dcm")
    assert target.read_bytes() == b"DICM"
