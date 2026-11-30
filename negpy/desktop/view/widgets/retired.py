from PyQt6.QtWidgets import QVBoxLayout, QWidget


def retired_layout(owner: QWidget) -> QVBoxLayout:
    """The layout of a hidden child of *owner* that holds controls the simplified UI does not show.

    Their sync code stays and may call setVisible(True): a hidden parent keeps them out of view,
    where a control with no parent would open as a window of its own."""
    layout = getattr(owner, "_retired_layout", None)
    if layout is None:
        holder = QWidget(owner)
        holder.setObjectName("retired_holder")
        holder.setVisible(False)
        layout = QVBoxLayout(holder)
        owner._retired_layout = layout
    return layout


def retire(owner: QWidget, *items) -> None:
    """Move widgets and layouts into *owner*'s hidden holder."""
    layout = retired_layout(owner)
    for item in items:
        if isinstance(item, QWidget):
            layout.addWidget(item)
        else:
            layout.addLayout(item)


def is_retired(widget: QWidget) -> bool:
    """True when *widget* sits in a hidden holder, so Find and the guides leave it out."""
    node = widget.parentWidget()
    while node is not None:
        if node.objectName() == "retired_holder":
            return True
        node = node.parentWidget()
    return False
