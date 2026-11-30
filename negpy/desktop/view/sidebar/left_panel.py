from negpy.kernel.system.i18n import tr

from PyQt6.QtWidgets import QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import labeled_action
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
        layout.setSpacing(THEME.space_lg)

        self.library_section = make_section(repo, tr("Library"), "library", library_tree, "mdi6.bookshelf", collapsible=False)
        layout.addWidget(self.library_section, 1)

        self.import_btn = labeled_action("fa5s.folder-plus", tr("Import…"), tr("Import: add a folder of scans to the Library as a roll."))
        self.export_btn = labeled_action(
            "fa5s.file-export",
            tr("Export…"),
            tr("Export: set the file format, size, border and folder, then save the frames."),
            primary=True,
        )
        self.import_btn.clicked.connect(lambda: library_tree.prompt_import_folder())
        self.export_btn.clicked.connect(open_export)

        actions = QWidget()
        actions.setObjectName("left_actions")
        col = QVBoxLayout(actions)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(THEME.space_sm)
        col.addWidget(self.import_btn)
        col.addWidget(self.export_btn)
        layout.addWidget(actions)
