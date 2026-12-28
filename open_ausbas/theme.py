"""Application colour themes.

The light theme is the original OpenAusBAS look; the dark theme keeps the
same warm greens/ambers but on a navy-charcoal surface. Widgets ask this
module for colours instead of hard-coding them, so switching themes is just
a restyle.
"""

LIGHT = {
    "name": "light",
    "bg": "#efeae0",
    "surface": "#ffffff",
    "surface_alt": "#f7f2e8",
    "text": "#24324a",
    "muted": "#6b6254",
    "border": "#d9cfbd",
    "border_soft": "#e7dfd1",
    "accent": "#1f9d78",
    "accent_dark": "#0a5a46",
    "button_bg": "#faf6ee",
    "button_hover": "#e9f3ed",
    "button_pressed": "#d6e9df",
    "disabled_bg": "#efeae0",
    "input_bg": "#fffdf8",
    "tab_bg": "#efe9dc",
    "tab_selected": "#fffdf8",
    "selection_bg": "#f3dfa4",
    "selection_text": "#24324a",
    "scroll": "#ded4c3",
    "chevron": "#24324a",
    "chevron_muted": "#5f574b",
    "ok": "#1f7d4d",
    "bad": "#b3261e",
    "warning_bg": "#f6e2a8",
    "warning_fg": "#5e4200",
    "palette": {
        "categories": "#f7f0e1",
        "categories_head": "#ecd9b8",
        "income": "#e8f4ee",
        "income_head": "#c3e2d3",
        "expenses": "#f9ece0",
        "expenses_head": "#efd0b0",
        "wages": "#fbf4dd",
        "wages_head": "#f5e1a8",
        "bas": "#e9eef5",
        "bas_head": "#c5d4e6",
        "reports": "#edf2ef",
        "reports_head": "#cddcd5",
    },
}

DARK = {
    "name": "dark",
    "bg": "#141b22",
    "surface": "#1e2731",
    "surface_alt": "#232d38",
    "text": "#e8edf3",
    "muted": "#9aa8b7",
    "border": "#344252",
    "border_soft": "#2a3644",
    "accent": "#3fbf92",
    "accent_dark": "#1f7d63",
    "button_bg": "#232d38",
    "button_hover": "#2d3d4a",
    "button_pressed": "#1a242e",
    "disabled_bg": "#1a222b",
    "input_bg": "#121920",
    "tab_bg": "#1a232d",
    "tab_selected": "#24313d",
    "selection_bg": "#3a5067",
    "selection_text": "#ffffff",
    "scroll": "#3d4d5e",
    "chevron": "#d7e0ea",
    "chevron_muted": "#a0adbb",
    "ok": "#5fd39a",
    "bad": "#ff8a80",
    "warning_bg": "#4b3a16",
    "warning_fg": "#ffe2a0",
    "palette": {
        "categories": "#2c271d",
        "categories_head": "#3b3222",
        "income": "#132c24",
        "income_head": "#1d4336",
        "expenses": "#2d211b",
        "expenses_head": "#402e23",
        "wages": "#2c2819",
        "wages_head": "#3b3520",
        "bas": "#1b2430",
        "bas_head": "#293a50",
        "reports": "#172822",
        "reports_head": "#234136",
    },
}

THEMES = {"light": LIGHT, "dark": DARK}
CURRENT = "light"


def set_theme(name):
    global CURRENT
    CURRENT = name if name in THEMES else "light"
    return CURRENT


def colors(name=None):
    return THEMES[name or CURRENT]


def palette(name=None):
    return colors(name)["palette"]


def is_dark(name=None):
    return colors(name)["name"] == "dark"


def toggle_name(name=None):
    return "light" if is_dark(name) else "dark"


def table_style(palette_key="reports"):
    c = colors()
    p = palette()
    head = p.get(palette_key, c["surface_alt"])
    return (
        "QTableWidget {"
        f" background-color: {c['surface']}; alternate-background-color: {head};"
        f" color: {c['text']}; gridline-color: {c['border_soft']};"
        f" selection-background-color: {c['selection_bg']};"
        f" selection-color: {c['selection_text']}; }}"
        f"QHeaderView {{ background-color: {head}; }}"
        "QHeaderView::section {"
        f" background-color: {head}; color: {c['text']}; padding: 5px 6px;"
        f" border: none; border-right: 1px solid {c['border']}; font-weight: 600; }}"
        "QTableCornerButton::section {"
        f" background-color: {head}; border: none; }}"
    )
