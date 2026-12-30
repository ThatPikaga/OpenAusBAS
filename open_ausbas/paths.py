"""Where OpenAusBAS keeps its files.

  <root>/              the app folder when running from a checkout
  <root>/data/         working .qbs copy OpenAusBAS opens
  <root>/backups/      timestamped backups made before the first change
  <root>/exports/      PDF / CSV / HTML output

When running as a packaged app (PyInstaller sets sys.frozen) or from one of the
source-install launchers (which place a .openausbas-source-install marker), the
root defaults to ~/Documents/OpenAusBAS so writable data stays outside the app.

Override the root with the OPEN_AUS_BAS_HOME environment variable. The GUI also
asks the user to choose a folder on first run and remembers it in a small
config file in the OS user-config folder.
"""
import json
import os
import sys

_ROOT = None


def is_frozen():
    return bool(getattr(sys, "frozen", False))


def is_source_install():
    """True for installs created by packaging/install-*.sh (not a checkout)."""
    return os.path.exists(os.path.join(resource_path(), ".openausbas-source-install"))


def resource_path(*parts):
    """Path to a bundled read-only resource in both source and frozen builds."""
    base = getattr(sys, "_MEIPASS", None)
    if base is None:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def config_file():
    """Location of the small file that remembers the chosen data folder.

    The path intentionally stays under ``OpenAusBAS`` so existing installs
    keep their chosen folder, Google Drive token and sync state across app
    name changes.
    """
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "OpenAusBAS", "config.json")


def config_dir():
    """Folder holding config.json, the Google token and sync state."""
    return os.path.dirname(config_file())


def _read_saved_root():
    try:
        with open(config_file(), encoding="utf-8") as f:
            value = json.load(f).get("home")
        if isinstance(value, str) and value.strip():
            return os.path.abspath(os.path.expanduser(value))
    except (OSError, ValueError, AttributeError):
        pass
    return None


def set_saved_root(path):
    """Remember the folder chosen by the user for future runs."""
    global _ROOT
    p = os.path.abspath(os.path.expanduser(path))
    _ROOT = p
    _ensure(p)
    cfg = config_file()
    try:
        os.makedirs(os.path.dirname(cfg), exist_ok=True)
        data = {}
        try:
            with open(cfg, encoding="utf-8") as f:
                data = json.load(f) or {}
        except (OSError, ValueError):
            data = {}
        data["home"] = p
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass
    return p


def root():
    global _ROOT
    env = os.environ.get("OPEN_AUS_BAS_HOME")
    if env:
        return os.path.abspath(os.path.expanduser(env))
    if _ROOT:
        return _ROOT
    saved = _read_saved_root()
    if saved:
        _ROOT = saved
        return _ROOT
    if is_frozen() or is_source_install():
        home = os.path.expanduser("~")
        documents = os.path.join(home, "Documents")
        base = documents if os.path.isdir(documents) else home
        return os.path.join(base, "OpenAusBAS")
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ensure(path):
    os.makedirs(path, exist_ok=True)
    return path


def data_dir():
    return _ensure(os.path.join(root(), "data"))


def backups_dir():
    return _ensure(os.path.join(root(), "backups"))


def exports_dir():
    return _ensure(os.path.join(root(), "exports"))


def default_qbs_path():
    """Path where a new working copy is created when none exists yet."""
    return os.path.join(data_dir(), "OpenAusBAS.qbs")


def default_qbs():
    """The working copy OpenAusBAS uses when no path is given."""
    p = default_qbs_path()
    return p if os.path.exists(p) else None


def import_qbs(source, name=None):
    """Copy a .qbs file into <root>/data/ and return the new path."""
    import shutil
    dst = os.path.join(data_dir(), name or os.path.basename(source))
    if os.path.abspath(source) != os.path.abspath(dst):
        shutil.copy2(source, dst)
    return dst
