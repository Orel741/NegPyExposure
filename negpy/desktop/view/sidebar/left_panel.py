from negpy.kernel.system.i18n import tr

import os

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import BOTTOM_BAR_HEIGHT, glass_card, glow, hint_label, labeled_action, tool_toggle
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.collapsible import make_section
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice

LEFT_PANEL_WIDTH = 236

# The Film Strip's mark filters the Library card offers, in its order.
_SHOW_FILTERS = ("all", "keepers", "rejected")


class _StatusDot(QWidget):
    """A small round light: the Hot Folder's on or off state."""

    SIZE = 8

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(self.SIZE, self.SIZE)
        self._on = False

    def set_on(self, on: bool) -> None:
        self._on = on
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(THEME.accent_blue if self._on else THEME.text_muted))
        p.drawEllipse(QRectF(0, 0, self.SIZE, self.SIZE))


class LeftPanel(QWidget):
    """The Library over the Import and Export buttons, at the window's left edge."""

    def __init__(self, repo, library_tree: QWidget, open_export, file_browser=None) -> None:
        super().__init__()
        self.setObjectName("left_panel")
        self.setFixedWidth(LEFT_PANEL_WIDTH)
        self.library_tree = library_tree
        self.file_browser = file_browser
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(THEME.space_2xl)

        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(THEME.space_lg)
        column.addWidget(library_tree, 1)

        self.library_section = make_section(repo, tr("Library"), "library", body, "mdi6.bookshelf", collapsible=False)
        self.library_section.set_bare()
        more_btn = getattr(library_tree, "more_btn", None)
        if more_btn is not None:
            more_btn.setProperty("boxed", False)
            more_btn.setAutoRaise(True)
            self.library_section.add_header_widget(more_btn)

        self.show_choice: SegmentedChoice | None = None
        self.hot_folder_card: QFrame | None = None
        if file_browser is not None:
            show_caption = QLabel(tr("Show"))
            show_caption.setObjectName("section_title")
            self.show_choice = SegmentedChoice(
                (("", tr("All")), ("", tr("Keep")), ("", tr("Reject"))),
                tr("Show all frames of the roll, or only its keepers or its rejects"),
                data=_SHOW_FILTERS,
            )
            self.show_choice.currentChanged.connect(lambda _i: file_browser.apply_sheet_filter(self.show_choice.currentData()))
            file_browser.sheet_filter_changed.connect(self._sync_show)
            column.addWidget(show_caption)
            column.addWidget(self.show_choice)
            column.addSpacing(THEME.space_lg)
            column.addWidget(self._build_hot_folder_card(file_browser))
            self._sync_show(file_browser.session.asset_model.sheet_filter)

        layout.addWidget(glass_card(self.library_section, stretch=0, margins=THEME.space_xl), 1)

        self.import_btn = labeled_action("", tr("Import"), tr("Import: add a folder of scans to the Library as a roll."))
        self.export_btn = labeled_action(
            "",
            tr("Export"),
            tr("Export: set the file format, size, border and folder, then save the frames."),
            primary=True,
        )
        self.import_btn.clicked.connect(lambda: library_tree.prompt_import_folder())
        self.export_btn.clicked.connect(open_export)

        actions = glass_card(margins=THEME.space_xl)
        actions.setFixedHeight(BOTTOM_BAR_HEIGHT)
        row = QHBoxLayout()
        row.setSpacing(THEME.space_lg)
        for btn in (self.import_btn, self.export_btn):
            btn.setProperty("bar", True)
            row.addWidget(btn, 1)
        glow(self.export_btn)
        bar = actions.layout()
        assert isinstance(bar, QVBoxLayout)
        bar.addLayout(row)
        layout.addWidget(actions)

    def _build_hot_folder_card(self, file_browser) -> QFrame:
        """The Hot Folder's state, with its switch: a tethered camera's folder, loaded as it fills."""
        card = QFrame()
        card.setProperty("film_base", True)
        row = QHBoxLayout(card)
        row.setContentsMargins(THEME.space_xl, THEME.space_lg, THEME.space_lg, THEME.space_lg)
        row.setSpacing(THEME.space_lg)
        self.hot_folder_dot = _StatusDot()
        row.addWidget(self.hot_folder_dot)
        text = QVBoxLayout()
        text.setSpacing(0)
        title = QLabel(tr("Hot Folder"))
        title.setObjectName("film_base_title")
        self.hot_folder_status = hint_label("")
        self.hot_folder_status.setWordWrap(False)
        text.addWidget(title)
        text.addWidget(self.hot_folder_status)
        row.addLayout(text, 1)
        action = file_browser.hot_folder_action
        self.hot_folder_toggle = tool_toggle("fa5s.fire", "", action.toolTip())
        self.hot_folder_toggle.clicked.connect(action.setChecked)
        row.addWidget(self.hot_folder_toggle)
        action.toggled.connect(lambda _on: self._sync_hot_folder())
        action.changed.connect(self._sync_hot_folder)
        self.hot_folder_card = card
        self._sync_hot_folder()
        return card

    def _sync_hot_folder(self) -> None:
        action = self.file_browser.hot_folder_action
        on = action.isChecked()
        folder = os.path.basename(self.file_browser.hot_folder_path())
        self.hot_folder_dot.set_on(on)
        self.hot_folder_toggle.setChecked(on)
        self.hot_folder_toggle.setEnabled(action.isEnabled())
        self.hot_folder_toggle.setToolTip(action.toolTip())
        self.hot_folder_status.setText(tr("Watching {value}", value=folder) if on and folder else tr("On") if on else tr("Off"))

    def _sync_show(self, mode: str) -> None:
        if self.show_choice is None:
            return
        self.show_choice.blockSignals(True)
        self.show_choice.setCurrentIndex(_SHOW_FILTERS.index(mode) if mode in _SHOW_FILTERS else 0)
        self.show_choice.blockSignals(False)
