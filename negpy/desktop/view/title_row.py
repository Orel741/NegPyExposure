from negpy.kernel.system.i18n import tr

from typing import Callable

import qtawesome as qta
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from negpy.desktop.view.shortcut_registry import tooltip_with_shortcut
from negpy.desktop.view.styles.templates import BAR_ICON_SIZE, BAR_TRACK_BUTTON_HEIGHT, TOP_ROW_HEIGHT
from negpy.desktop.view.styles.theme import THEME


def _track_button(icon_name: str, tooltip: str, action: Callable[[], None]) -> QPushButton:
    btn = QPushButton()
    btn.setFlat(True)
    btn.setIcon(qta.icon(icon_name, color=THEME.text_secondary, color_disabled=THEME.text_muted))
    btn.setIconSize(QSize(BAR_ICON_SIZE, BAR_ICON_SIZE))
    btn.setFixedSize(BAR_TRACK_BUTTON_HEIGHT + THEME.space_md, BAR_TRACK_BUTTON_HEIGHT)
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
        row.setContentsMargins(THEME.space_md, 0, 0, 0)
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
        track_row.setContentsMargins(THEME.space_xs, THEME.space_xs, THEME.space_xs, THEME.space_xs)
        track_row.setSpacing(0)
        self.find_btn = _track_button("fa5s.search", tooltip_with_shortcut(tr("Find a control, card or action…"), "command_palette"), find)
        self.undo_btn = _track_button("mdi6.undo", tooltip_with_shortcut(tr("Undo"), "undo"), undo)
        self.redo_btn = _track_button("mdi6.redo", tooltip_with_shortcut(tr("Redo"), "redo"), redo)
        for btn in (self.find_btn, self.undo_btn, self.redo_btn):
            track_row.addWidget(btn)
        row.addWidget(track, 0, Qt.AlignmentFlag.AlignVCenter)
        self.set_roll("")

    def set_roll(self, name: str) -> None:
        self.roll_label.setText(name)
        self.separator.setVisible(bool(name))
