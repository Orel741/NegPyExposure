"""Thin stroked icons for the canvas bar, the title row and the Film Base card, drawn from SVG paths
on a 24-unit grid. A QIcon holds each mode's color, so a disabled or checked button recolors itself."""

from functools import lru_cache

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from negpy.desktop.view.styles.theme import THEME

# Each icon: its SVG body and its stroke width on the 24-unit grid.
_ICONS: dict[str, tuple[str, float]] = {
    "rotate_ccw": ('<path d="M3 4v6h6"/><path d="M3.5 15a9 9 0 102.1-9.4L3 10"/>', 1.7),
    "rotate_cw": ('<path d="M21 4v6h-6"/><path d="M20.5 15a9 9 0 11-2.1-9.4L21 10"/>', 1.7),
    "flip": ('<path d="M12 3v18"/><path d="M8 7L3 17h5z"/><path d="M16 7l5 10h-5z"/>', 1.7),
    "crop": ('<path d="M6 2v14a2 2 0 002 2h14"/><path d="M18 22V8a2 2 0 00-2-2H2"/>', 1.7),
    "level": ('<path d="M3 12h18"/><circle cx="12" cy="12" r="3"/>', 1.7),
    "more": ('<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>', 2.0),
    "pencil": ('<path d="M2 22l1-5L14 6l4 4L7 21z"/><path d="M14 6l3-3a2.1 2.1 0 013 0l1 1a2.1 2.1 0 010 3l-3 3"/>', 2.0),
    "undo": ('<path d="M9 14L4 9l5-5"/><path d="M4 9h11a5 5 0 010 10h-3"/>', 1.8),
    "redo": ('<path d="M15 14l5-5-5-5"/><path d="M20 9H9a5 5 0 000 10h3"/>', 1.8),
    "search": ('<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>', 1.8),
    "chevron_down": ('<path d="M7 10l5 5 5-5"/>', 2.5),
}

# Pixmap sizes the icon carries: the bar's sizes at 1x and 2x, so a HiDPI screen gets sharp lines.
_SIZES = (12, 15, 16, 17, 18, 24, 30, 32, 34, 36)


def _pixmap(name: str, color: str, size: int) -> QPixmap:
    body, stroke = _ICONS[name]
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{QColor(color).name()}" '
        f'stroke-opacity="{QColor(color).alphaF():.3f}" stroke-width="{stroke}" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</svg>'
    )
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(painter, QRectF(0, 0, size, size))
    painter.end()
    return pix


@lru_cache(maxsize=None)
def line_icon(name: str, color: str = THEME.text_secondary, color_on: str | None = None, color_disabled: str = THEME.text_muted) -> QIcon:
    """The named icon in `color`; `color_on` for a checked button, `color_disabled` while disabled."""
    icon = QIcon()
    for size in _SIZES:
        icon.addPixmap(_pixmap(name, color, size), QIcon.Mode.Normal, QIcon.State.Off)
        icon.addPixmap(_pixmap(name, color_on or color, size), QIcon.Mode.Normal, QIcon.State.On)
        icon.addPixmap(_pixmap(name, color_disabled, size), QIcon.Mode.Disabled, QIcon.State.Off)
        icon.addPixmap(_pixmap(name, color_disabled, size), QIcon.Mode.Disabled, QIcon.State.On)
    return icon
