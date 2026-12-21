"""Qt-free print-management simulation state."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class ImageBox:
    position: int
    pixel_data: bytes | None = None


@dataclass(slots=True)
class FilmBox:
    layout: str = "STANDARD\\1,1"
    image_boxes: list[ImageBox] = field(default_factory=lambda: [ImageBox(1)])


@dataclass(slots=True)
class FilmSession:
    medium_type: str = "PAPER"
    film_boxes: list[FilmBox] = field(default_factory=list)

    def create_film_box(self, layout: str = "STANDARD\\1,1") -> FilmBox:
        box = FilmBox(layout=layout)
        self.film_boxes.append(box)
        return box
