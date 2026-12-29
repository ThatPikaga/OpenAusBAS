"""Light-themed file dialogs, even when the app is in dark mode."""
import os

from PySide6.QtWidgets import QDialog, QFileDialog

from . import theme


def _stylesheet():
    c = theme.colors("light")
    return f"""
QFileDialog {{ background-color: {c['bg']}; color: {c['text']}; }}
QFileDialog QLabel {{ color: {c['text']}; }}
QFileDialog QLineEdit, QFileDialog QComboBox {{
    background-color: {c['surface']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 6px; padding: 3px 6px; }}
QFileDialog QTreeView, QFileDialog QListView {{
    background-color: {c['surface']}; alternate-background-color: {c['surface_alt']};
    color: {c['text']}; border: 1px solid {c['border']};
    selection-background-color: {c['selection_bg']};
    selection-color: {c['selection_text']}; }}
QFileDialog QHeaderView::section {{
    background-color: {c['surface_alt']}; color: {c['text']};
    padding: 4px 6px; border: none; border-right: 1px solid {c['border']}; }}
QFileDialog QPushButton {{
    background-color: {c['button_bg']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 7px; padding: 5px 12px; }}
QFileDialog QPushButton:hover {{
    background-color: {c['button_hover']}; border-color: {c['accent']}; }}
QFileDialog QToolButton {{
    background-color: {c['button_bg']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 6px; }}
QFileDialog QScrollBar:vertical, QFileDialog QScrollBar:horizontal {{
    background: transparent; }}
QFileDialog QScrollBar::handle:vertical, QFileDialog QScrollBar::handle:horizontal {{
    background: {c['scroll']}; border-radius: 5px; }}
"""


def _dialog(parent, caption, directory, file_filter, save=False):
    dlg = QFileDialog(parent, caption, directory, file_filter)
    dlg.setOption(QFileDialog.Option.DontUseNativeDialog, True)
    dlg.setStyleSheet(_stylesheet())
    if save:
        dlg.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dlg.setFileMode(QFileDialog.FileMode.AnyFile)
        if directory:
            dlg.setDirectory(os.path.dirname(directory) or ".")
            dlg.selectFile(os.path.basename(directory))
    else:
        dlg.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
        dlg.setFileMode(QFileDialog.FileMode.ExistingFile)
        if directory and os.path.isdir(directory):
            dlg.setDirectory(directory)
    return dlg


def get_open_file_name(parent, caption, directory, file_filter):
    dlg = _dialog(parent, caption, directory, file_filter)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None
    files = dlg.selectedFiles()
    return files[0] if files else None


def get_save_file_name(parent, caption, directory, file_filter):
    dlg = _dialog(parent, caption, directory, file_filter, save=True)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None
    files = dlg.selectedFiles()
    return files[0] if files else None


def get_existing_directory(parent, caption, directory):
    dlg = QFileDialog(parent, caption, directory)
    dlg.setOption(QFileDialog.Option.DontUseNativeDialog, True)
    dlg.setOption(QFileDialog.Option.ShowDirsOnly, True)
    dlg.setStyleSheet(_stylesheet())
    dlg.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
    dlg.setFileMode(QFileDialog.FileMode.Directory)
    dlg.setDirectory(directory)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return None
    files = dlg.selectedFiles()
    return files[0] if files else None
