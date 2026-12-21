"""Optional PySide6 desktop shell.

Importing the core package does not require the optional Qt dependency.
"""


def main() -> int:
    """Launch the Qt shell, raising a useful error when the extra is absent."""
    try:
        from .app import main as launch
    except ImportError as exc:
        raise RuntimeError(
            "The GUI requires the optional dependency; run `uv sync --extra gui`."
        ) from exc
    return launch()


__all__ = ["main"]
