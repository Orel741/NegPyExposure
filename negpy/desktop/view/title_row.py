from negpy.kernel.system.i18n import tr

from typing import Callable

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from negpy.desktop.view.shortcut_registry import tooltip_with_shortcut
from negpy.desktop.view.styles.line_icons import line_icon
from negpy.desktop.view.styles.templates import LINE_ICON_SIZE, TOP_ROW_HEIGHT
from negpy.desktop.view.styles.theme import THEME


# The mockup's track buttons.
_BUTTON_W = 34
_BUTTON_H = 26


def _track_button(icon_name: str, tooltip: str, action: Callable[[], None]) -> QPushButton:
    btn = QPushButton()
    btn.setFlat(True)
    btn.setIcon(line_icon(icon_name, color=THEME.text_secondary))
    btn.setIconSize(QSize(LINE_ICON_SIZE, LINE_ICON_SIZE))
    btn.setFixedSize(_BUTTON_W, _BUTTON_H)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setToolTip(tooltip)
    btn.clicked.connect(action)
    return btn


class TitleRow(QWidget):
    """The window's top row: NegPy and the open roll's name, with Find, Undo and Redo at the right."""

    def __init__(self, find: Callable[[], None], undo: Callable[[], None], redo: Callable[[], None]) -> None:
        super().__init__()
        self.setObjectName("title_row")
        self.setFixedHeight(TOP_ROW_HEIGHT)
        row = QHBoxLayout(self)
        # The row's content sits in its top 32 px; the 12 px under it is the gap above the columns.
        row.setContentsMargins(THEME.space_md, 0, THEME.space_sm, THEME.space_xl)
        row.setSpacing(THEME.space_lg)

        app_name = QLabel(tr("NegPy"))
        app_name.setObjectName("title_app")
        self.separator = QLabel("/")
        self.separator.setObjectName("title_roll")
        self.roll_label = QLabel()
        self.roll_label.setObjectName("title_roll")
        for label in (app_name, self.separator, self.roll_label):
            row.addWidget(label)
        row.addStretch(1)

        track = QFrame()
        track.setObjectName("title_track")
        track_row = QHBoxLayout(track)
        track_row.setContentsMargins(THEME.space_xs + 1, THEME.space_xs + 1, THEME.space_xs + 1, THEME.space_xs + 1)
        track_row.setSpacing(THEME.space_xs)
        self.find_btn = _track_button("search", tooltip_with_shortcut(tr("Find a control, card or action…"), "command_palette"), find)
        self.undo_btn = _track_button("undo", tooltip_with_shortcut(tr("Undo"), "undo"), undo)
        self.redo_btn = _track_button("redo", tooltip_with_shortcut(tr("Redo"), "redo"), redo)
        for btn in (self.find_btn, self.undo_btn, self.redo_btn):
            track_row.addWidget(btn)
        row.addWidget(track, 0, Qt.AlignmentFlag.AlignVCenter)
        self.set_roll("")

    def set_roll(self, name: str) -> None:
        self.roll_label.setText(name)
        self.separator.setVisible(bool(name))
