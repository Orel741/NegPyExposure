from negpy.kernel.system.i18n import tr

import os

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QAbstractScrollArea, QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import (
    BOTTOM_BAR_BUTTON_HEIGHT,
    BOTTOM_BAR_HEIGHT,
    glass_card,
    glow,
    hint_label,
    labeled_action,
    tool_toggle,
)
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.collapsible import BARE_HEADER_HEIGHT, make_section
from negpy.desktop.view.widgets.segmented_choice import SegmentedChoice

LEFT_PANEL_WIDTH = 236
# The mockup's insets: a list and a bar's buttons sit 15 px in from the card's outer edge (14 inside its border), a caption
# 6 px further; the Show control is 34 px tall.
_CARD_SIDE = 14
_CAPTION_INDENT = 6
_SHOW_HEIGHT = 34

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
        column.setSpacing(0)
        # The rolls take only the height they need; Show sits under them and the Hot Folder at the foot.
        library_tree.show_tally = False
        library_tree.tally_label.hide()
        library_tree.tree.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
        library_tree.tree.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        library_tree.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        column.addWidget(library_tree)

        self.library_section = make_section(repo, tr("Library"), "library", body, "mdi6.bookshelf", collapsible=False)
        self.library_section.set_bare(gap=THEME.space_md)
        self.library_section.title_label.setIndent(_CAPTION_INDENT)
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
            show_caption.setIndent(_CAPTION_INDENT)
            show_caption.setFixedHeight(BARE_HEADER_HEIGHT)
            self.show_choice = SegmentedChoice(
                (("", tr("All")), ("", tr("Keep")), ("", tr("Reject"))),
                tr("Show all frames of the roll, or only its keepers or its rejects"),
                data=_SHOW_FILTERS,
            )
            self.show_choice.setFixedHeight(_SHOW_HEIGHT)
            self.show_choice.set_tab_look()
            self.show_choice.currentChanged.connect(lambda _i: file_browser.apply_sheet_filter(self.show_choice.currentData()))
            file_browser.sheet_filter_changed.connect(self._sync_show)
            column.addSpacing(THEME.space_2xl)
            column.addWidget(show_caption)
            column.addSpacing(THEME.space_sm)
            column.addWidget(self.show_choice)
            column.addStretch(1)
            column.addWidget(self._build_hot_folder_card(file_browser))
            self._sync_show(file_browser.session.asset_model.sheet_filter)
        else:
            column.addStretch(1)

        card = glass_card(self.library_section, stretch=0)
        # The mockup's card: the caption row 13 px under the top edge, the Hot Folder 19 px over the bottom.
        card.layout().setContentsMargins(_CARD_SIDE, THEME.space_xl, _CARD_SIDE, THEME.space_2xl + 2)
        layout.addWidget(card, 1)

        self.import_btn = labeled_action("", tr("Import"), tr("Import: add a folder of scans to the Library as a roll."))
        self.export_btn = labeled_action(
            "",
            tr("Export"),
            tr("Export: set the file format, size, border and folder, then save the frames."),
            primary=True,
        )
        self.import_btn.clicked.connect(lambda: library_tree.prompt_import_folder())
        self.export_btn.clicked.connect(open_export)

        actions = glass_card(margins=0)
        actions.layout().setContentsMargins(_CARD_SIDE, 0, _CARD_SIDE, 0)
        actions.setFixedHeight(BOTTOM_BAR_HEIGHT)
        row = QHBoxLayout()
        row.setSpacing(THEME.space_lg)
        for btn in (self.import_btn, self.export_btn):
            btn.setProperty("bar", True)
            btn.setFixedHeight(BOTTOM_BAR_BUTTON_HEIGHT)
            row.addWidget(btn, 1)
        glow(self.export_btn)
        bar = actions.layout()
        assert isinstance(bar, QVBoxLayout)
        bar.addStretch(1)
        bar.addLayout(row)
        bar.addStretch(1)
        layout.addWidget(actions)

    def _build_hot_folder_card(self, file_browser) -> QFrame:
        """The Hot Folder's state, with its switch: a tethered camera's folder, loaded as it fills."""
        card = QFrame()
        card.setProperty("film_base", True)
        row = QHBoxLayout(card)
        row.setContentsMargins(THEME.space_xl, THEME.space_xl, THEME.space_xl, THEME.space_xl)
        row.setSpacing(THEME.space_lg + 2)
        self.hot_folder_dot = _StatusDot()
        row.addWidget(self.hot_folder_dot)
        text = QVBoxLayout()
        text.setSpacing(THEME.space_xs)
        title = QLabel(tr("Hot Folder"))
        title.setObjectName("hot_folder_title")
        self.hot_folder_status = hint_label("")
        self.hot_folder_status.setObjectName("hot_folder_status")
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
        if self.hot_folder_card is not None and self.hot_folder_card.property("hot_on") != on:
            self.hot_folder_card.setProperty("hot_on", on)
            self.hot_folder_card.style().unpolish(self.hot_folder_card)
            self.hot_folder_card.style().polish(self.hot_folder_card)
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
