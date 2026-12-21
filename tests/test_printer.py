from dicom_inspector.printer import FilmSession


def test_virtual_printer_builds_film_session_and_boxes() -> None:
    session = FilmSession()
    box = session.create_film_box("STANDARD\\2,2")
    assert session.film_boxes == [box]
    assert box.layout == "STANDARD\\2,2"
    assert box.image_boxes[0].position == 1
