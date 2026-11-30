from negpy.kernel.system.i18n import tr

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import BOTTOM_BAR_HEIGHT, glass_card, labeled_action
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.collapsible import make_section

LEFT_PANEL_WIDTH = 248


class LeftPanel(QWidget):
    """The Library over the Import and Export buttons, at the window's left edge."""

    def __init__(self, repo, library_tree: QWidget, open_export) -> None:
        super().__init__()
        self.setObjectName("left_panel")
        self.setFixedWidth(LEFT_PANEL_WIDTH)
        self.library_tree = library_tree
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(THEME.space_xl)

        self.library_section = make_section(repo, tr("Library"), "library", library_tree, "mdi6.bookshelf", collapsible=False)
        layout.addWidget(glass_card(self.library_section, stretch=0, margins=THEME.space_sm), 1)

        self.import_btn = labeled_action("fa5s.folder-plus", tr("Import…"), tr("Import: add a folder of scans to the Library as a roll."))
        self.export_btn = labeled_action(
            "fa5s.file-export",
            tr("Export…"),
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
        bar = actions.layout()
        assert isinstance(bar, QVBoxLayout)
        bar.addLayout(row)
        layout.addWidget(actions)
