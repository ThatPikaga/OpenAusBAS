"""Application colour themes and UI layouts.

The classic light theme is the original OpenAusBAS look; the classic dark
theme keeps the same warm greens/ambers but on a navy-charcoal surface.  On
top of that, three independent layouts are available:

  * classic  - the original spacing and radii (default)
  * emerald  - modern green & gold with softer surfaces and larger radii
  * compact  - denser controls with tighter radii and smaller text

Widgets ask this module for colours and metrics instead of hard-coding them,
so switching theme or layout is just a restyle.
"""

CLASSIC_LIGHT = {
    "name": "light",
    "layout": "classic",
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

CLASSIC_DARK = {
    "name": "dark",
    "layout": "classic",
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

EMERALD_LIGHT = {
    "name": "light",
    "layout": "emerald",
    "bg": "#F4F6F2",
    "surface": "#FFFFFF",
    "surface_alt": "#EEF3EC",
    "text": "#15251F",
    "muted": "#5B6B63",
    "border": "#CCD8D0",
    "border_soft": "#E1E9E3",
    "accent": "#0A6B4F",
    "accent_dark": "#084C39",
    "gold": "#C8962E",
    "button_bg": "#F7FAF6",
    "button_hover": "#E5F1EB",
    "button_pressed": "#D3E7DC",
    "disabled_bg": "#EDF1EC",
    "input_bg": "#FFFFFF",
    "tab_bg": "#E8EFE9",
    "tab_selected": "#FFFFFF",
    "selection_bg": "#CBE6D8",
    "selection_text": "#0C3428",
    "scroll": "#C9D7CE",
    "chevron": "#15251F",
    "chevron_muted": "#4E6258",
    "ok": "#0A6B4F",
    "bad": "#B3261E",
    "warning_bg": "#F6E7BE",
    "warning_fg": "#5A4100",
    "palette": {
        "categories": "#F5F3E8",
        "categories_head": "#E8DDBD",
        "income": "#E9F4EE",
        "income_head": "#CBE6D8",
        "expenses": "#FAF0E4",
        "expenses_head": "#EFD9BD",
        "wages": "#F8F2DC",
        "wages_head": "#EEDFB0",
        "bas": "#EAF0F5",
        "bas_head": "#CCDAE6",
        "reports": "#ECF3EE",
        "reports_head": "#CDE1D5",
    },
}

EMERALD_DARK = {
    "name": "dark",
    "layout": "emerald",
    "bg": "#0F1A16",
    "surface": "#16241E",
    "surface_alt": "#1C2E26",
    "text": "#E8F1EC",
    "muted": "#9AB0A4",
    "border": "#2E4439",
    "border_soft": "#24362D",
    "accent": "#42C494",
    "accent_dark": "#0A6B4F",
    "gold": "#E0B654",
    "button_bg": "#1B2B24",
    "button_hover": "#243A30",
    "button_pressed": "#132119",
    "disabled_bg": "#131F1A",
    "input_bg": "#0C1612",
    "tab_bg": "#14231C",
    "tab_selected": "#1D3128",
    "selection_bg": "#2F5B48",
    "selection_text": "#FFFFFF",
    "scroll": "#375347",
    "chevron": "#DCEDE4",
    "chevron_muted": "#A6BCB0",
    "ok": "#5FD9A8",
    "bad": "#FF8A80",
    "warning_bg": "#463A15",
    "warning_fg": "#FFE2A0",
    "palette": {
        "categories": "#24251C",
        "categories_head": "#333323",
        "income": "#122C22",
        "income_head": "#1B4334",
        "expenses": "#2B211A",
        "expenses_head": "#3D2E21",
        "wages": "#292719",
        "wages_head": "#38351F",
        "bas": "#16242C",
        "bas_head": "#243A48",
        "reports": "#14271F",
        "reports_head": "#1E4032",
    },
}

COMPACT_LIGHT = dict(
    EMERALD_LIGHT,
    layout="compact",
    surface_alt="#F0F4EF",
    button_bg="#FFFFFF",
    button_hover="#E8F1EC",
    button_pressed="#D8E8DF",
    tab_bg="#EAF0EB",
    palette=dict(EMERALD_LIGHT["palette"]),
)

COMPACT_DARK = dict(
    EMERALD_DARK,
    layout="compact",
    surface_alt="#18261F",
    button_bg="#16241E",
    button_hover="#1F3329",
    button_pressed="#111D17",
    tab_bg="#101C17",
    palette=dict(EMERALD_DARK["palette"]),
)

LIGHT = CLASSIC_LIGHT
DARK = CLASSIC_DARK
THEMES = {"light": LIGHT, "dark": DARK}

LAYOUT_THEMES = {
    "classic": {"light": CLASSIC_LIGHT, "dark": CLASSIC_DARK},
    "emerald": {"light": EMERALD_LIGHT, "dark": EMERALD_DARK},
    "compact": {"light": COMPACT_LIGHT, "dark": COMPACT_DARK},
}

LAYOUT_METRICS = {
    "classic": {
        "layout": "classic",
        "radius": 9,
        "radius_small": 6,
        "radius_large": 10,
        "pad": 5,
        "pad_h": 12,
        "page_margin": 8,
        "button_padding": "5px 12px",
        "tab_padding": "6px 14px",
        "input_padding": "3px 6px",
        "combo_padding": "4px 26px 4px 11px",
        "combo_min_height": 19,
        "table_padding": "5px 6px",
        "banner_padding": "8px 12px",
        "banner_radius": 5,
        "warning_padding": "7px 10px",
        "banner_font": 15,
        "banner_small_font": 13,
        "card_pad_h": 14,
        "card_pad_v": 12,
        "card_spacing": 7,
        "card_radius": 10,
        "tab_icon": 20,
        "font_scale": 1.0,
        "base_font_px": None,
        "section_title_px": 14,
        "calc_heading_px": 20,
        "calc_title_px": 13,
        "calc_section_px": 14,
        "calc_big_px": 22,
        "calc_value_px": 14,
    },
    "emerald": {
        "layout": "emerald",
        "radius": 14,
        "radius_small": 10,
        "radius_large": 16,
        "pad": 8,
        "pad_h": 16,
        "page_margin": 14,
        "button_padding": "8px 16px",
        "tab_padding": "9px 18px",
        "input_padding": "6px 10px",
        "combo_padding": "7px 30px 7px 14px",
        "combo_min_height": 22,
        "table_padding": "8px 10px",
        "banner_padding": "11px 16px",
        "banner_radius": 10,
        "warning_padding": "10px 14px",
        "banner_font": 16,
        "banner_small_font": 14,
        "card_pad_h": 18,
        "card_pad_v": 16,
        "card_spacing": 11,
        "card_radius": 16,
        "tab_icon": 22,
        "font_scale": 1.07,
        "base_font_px": 14,
        "section_title_px": 15,
        "calc_heading_px": 22,
        "calc_title_px": 14,
        "calc_section_px": 15,
        "calc_big_px": 24,
        "calc_value_px": 15,
    },
    "compact": {
        "layout": "compact",
        "radius": 5,
        "radius_small": 4,
        "radius_large": 6,
        "pad": 3,
        "pad_h": 8,
        "page_margin": 4,
        "button_padding": "3px 8px",
        "tab_padding": "4px 10px",
        "input_padding": "2px 4px",
        "combo_padding": "2px 22px 2px 7px",
        "combo_min_height": 16,
        "table_padding": "3px 4px",
        "banner_padding": "5px 8px",
        "banner_radius": 4,
        "warning_padding": "4px 7px",
        "banner_font": 13,
        "banner_small_font": 12,
        "card_pad_h": 8,
        "card_pad_v": 8,
        "card_spacing": 4,
        "card_radius": 6,
        "tab_icon": 16,
        "font_scale": 0.86,
        "base_font_px": 11,
        "section_title_px": 12,
        "calc_heading_px": 17,
        "calc_title_px": 11,
        "calc_section_px": 12,
        "calc_big_px": 19,
        "calc_value_px": 12,
    },
}

CURRENT = "light"
CURRENT_LAYOUT = "classic"


def set_theme(name):
    global CURRENT
    CURRENT = name if name in THEMES else "light"
    return CURRENT


def set_layout(name):
    global CURRENT_LAYOUT
    CURRENT_LAYOUT = name if name in LAYOUT_THEMES else "classic"
    return CURRENT_LAYOUT


def layout_name():
    return CURRENT_LAYOUT


def metrics(layout=None):
    key = layout if layout in LAYOUT_METRICS else CURRENT_LAYOUT
    return dict(LAYOUT_METRICS.get(key, LAYOUT_METRICS["classic"]))


def colors(name=None):
    if name in THEMES:
        return THEMES[name]
    return LAYOUT_THEMES.get(CURRENT_LAYOUT, LAYOUT_THEMES["classic"]).get(
        CURRENT, CLASSIC_LIGHT)


def palette(name=None):
    return colors(name)["palette"]


def is_dark(name=None):
    return colors(name)["name"] == "dark"


def toggle_name(name=None):
    return "light" if is_dark(name) else "dark"


def table_style(palette_key="reports"):
    c = colors()
    p = palette()
    m = metrics()
    head = p.get(palette_key, c["surface_alt"])
    return (
        "QTableWidget {"
        f" background-color: {c['surface']}; alternate-background-color: {head};"
        f" color: {c['text']}; gridline-color: {c['border_soft']};"
        f" selection-background-color: {c['selection_bg']};"
        f" selection-color: {c['selection_text']}; }}"
        f"QHeaderView {{ background-color: {head}; }}"
        "QHeaderView::section {"
        f" background-color: {head}; color: {c['text']};"
        f" padding: {m['table_padding']};"
        f" border: none; border-right: 1px solid {c['border']}; font-weight: 600; }}"
        "QTableCornerButton::section {"
        f" background-color: {head}; border: none; }}"
    )
