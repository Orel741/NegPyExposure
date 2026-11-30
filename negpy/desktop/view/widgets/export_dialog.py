from negpy.kernel.system.i18n import tr

from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from negpy.desktop.view.styles.templates import pin_button_box
from negpy.desktop.view.styles.theme import THEME
from negpy.desktop.view.widgets.dialog_geometry import remember_dialog_geometry


class ExportDialog(QDialog):
    """The export settings and the Border card in one window. The panels stay owned by
    RightPanel, which builds them once; this dialog only shows them."""

    def __init__(self, export_panel: QWidget, border_section: QWidget, parent=None, *, repo=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Export"))
        self.resize(460, 720)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(THEME.space_lg, THEME.space_lg, THEME.space_lg, THEME.space_lg)
        layout.setSpacing(THEME.space_lg)
        layout.addWidget(border_section)
        layout.addWidget(export_panel, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        pin_button_box(buttons)
        layout.addWidget(buttons)
        remember_dialog_geometry(self, repo, "export")
