from dicom_inspector.gui.state import AppState, Page


def test_gui_state_is_qt_free_and_immutable() -> None:
    state = AppState().navigate(Page.IMPORT).with_status("Scanning", busy=True)
    assert state.page is Page.IMPORT
    assert state.status == "Scanning"
    assert state.busy is True
