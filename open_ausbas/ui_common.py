"""Small shared widget helpers for the desktop UI."""
from PySide6.QtWidgets import QLabel

from . import abn as abn_mod
from . import theme

ABN_STATUS_TOOLTIP = (
    "Checksum validates format only - it does not confirm the business "
    "is registered."
)


def update_abn_status(text, label):
    """Update an ABN status label's message and themed colour."""
    text = str(text or "").strip()
    if not text:
        label.setText("")
        return
    if abn_mod.valid_abn(text):
        label.setText("\u2713 ABN checksum valid")
        label.setStyleSheet(theme.label_style("ok", weight=600))
    else:
        label.setText("\u2717 ABN checksum invalid")
        label.setStyleSheet(theme.label_style("bad", weight=600))


def muted_label(text="", parent=None, *, word_wrap=True):
    """A muted hint label used by settings and dialog forms."""
    label = QLabel(text, parent)
    label.setWordWrap(word_wrap)
    label.setObjectName("muted")
    return label
