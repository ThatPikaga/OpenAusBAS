"""Application colour themes, layouts and UI styles.

Colour themes and layouts are independent:

  * Colour themes: classic (the original look), emerald, ocean, sunset,
    violet, rose, forest, nord, amber and contrast (accessible
    black/white/yellow high contrast). Every colour theme has a full light
    and dark variant.
  * Layouts: classic (original spacing), compact (denser controls and smaller
    text) and spacious (roomier padding, larger radii and text). A layout only
    changes metrics, never colours.
  * UI styles: rounded, flat, sharp and outlined overlay radii and borders on
    top of the active layout.

The light/dark mode is independent of both. Widgets ask this module for
colours and metrics instead of hard-coding them, so switching colour theme,
layout, UI style or light/dark is just a restyle.
"""


def _icons(categories, income, expenses, wages, bas, reports, worksheets,
           calculator, help, health):
    """Build a per-screen tab icon palette in the canonical key order."""
    return {
        "categories": categories,
        "income": income,
        "expenses": expenses,
        "wages": wages,
        "bas": bas,
        "reports": reports,
        "worksheets": worksheets,
        "calculator": calculator,
        "help": help,
        "health": health,
    }


CLASSIC_ICONS = _icons(
    "#b87a2f", "#1f9d78", "#a8552b", "#a67c1a", "#4b699b",
    "#7a5aa8", "#0d775c", "#ce842c", "#9c7714", "#2b7f8f",
)

EMERALD_LIGHT_ICONS = _icons(
    "#8a6410", "#0a6b4f", "#a8552b", "#9a7314", "#2a6851",
    "#2e6b56", "#0b6a4f", "#8a6410", "#6f5b11", "#2b7f8f",
)

EMERALD_DARK_ICONS = _icons(
    "#9b7414", "#1b8a63", "#bc6031", "#a67c1a", "#274662",
    "#31886d", "#074d39", "#9b7414", "#957616", "#2b8a9a",
)

OCEAN_LIGHT_ICONS = _icons(
    "#3a6ea5", "#127a5c", "#a8552b", "#9a7b1a", "#16324a",
    "#316d9e", "#08345d", "#2b7f8f", "#4f6d84", "#2b7f8f",
)

OCEAN_DARK_ICONS = _icons(
    "#4f88c4", "#2a9578", "#c26f4e", "#a88a1e", "#2b4f6e",
    "#478abe", "#14517d", "#2d91a1", "#6f8fa8", "#3a9aad",
)

SUNSET_LIGHT_ICONS = _icons(
    "#a8552b", "#5a7d32", "#b4532a", "#9a6f1a", "#412a1f",
    "#8a5a36", "#a34b21", "#a8702a", "#815f15", "#2b7f8f",
)

SUNSET_DARK_ICONS = _icons(
    "#c06d3d", "#6b8f3a", "#c16c47", "#b08a24", "#634436",
    "#ac774a", "#cf6334", "#b87a2f", "#a0802a", "#3a9aad",
)

VIOLET_LIGHT_ICONS = _icons(
    "#8a6410", "#2c7a54", "#a8552b", "#9a7314", "#27243f",
    "#645298", "#6546bf", "#8f6f1a", "#625b79", "#2b7f8f",
)

VIOLET_DARK_ICONS = _icons(
    "#a88222", "#3f9a6f", "#b8613f", "#b08a24", "#3c375a",
    "#7767aa", "#7a61bf", "#9a7a1e", "#8f88a8", "#3a9aad",
)

ROSE_LIGHT_ICONS = _icons(
    "#9c5a6e", "#2c7a54", "#b4532a", "#9a7314", "#a93660",
    "#8d4c6d", "#93496e", "#b06a3a", "#7a5a6b", "#2b7f8f",
)

ROSE_DARK_ICONS = _icons(
    "#c07a90", "#3f9a6f", "#c06a45", "#b08a24", "#d06088",
    "#b56588", "#792d49", "#c47a5a", "#a88a9a", "#3a9aad",
)

FOREST_LIGHT_ICONS = _icons(
    "#7a6a2a", "#1f7a4a", "#a8552b", "#8a6a1a", "#153c26",
    "#337657", "#0e3d29", "#6b7a1f", "#607115", "#2b7f8f",
)

FOREST_DARK_ICONS = _icons(
    "#a39638", "#3da771", "#c06a45", "#b08a24", "#3f9a6b",
    "#4ea57a", "#2f8a56", "#839f35", "#8a9a3a", "#3a9aad",
)

NORD_LIGHT_ICONS = _icons(
    "#5a6f8a", "#2f7a5f", "#a85a3a", "#8a7a2a", "#1d3751",
    "#3b6f9e", "#2d7097", "#4a7a8a", "#5f6b7b", "#2b7f8f",
)

NORD_DARK_ICONS = _icons(
    "#7f96b0", "#4da07f", "#c38162", "#a89347", "#6795c3",
    "#6598cd", "#6296bf", "#5f9aaa", "#8496ad", "#3b9db0",
)

AMBER_LIGHT_ICONS = _icons(
    "#a86a12", "#317f57", "#af592d", "#926a11", "#553408",
    "#9b651d", "#4f370f", "#a8702a", "#8c6c14", "#2b7f8f",
)

AMBER_DARK_ICONS = _icons(
    "#ba8d33", "#4ea274", "#c97f5f", "#b28c24", "#c1862e",
    "#c08a3a", "#cc8127", "#c08a2a", "#a8903a", "#3b9eb1",
)

CONTRAST_LIGHT_ICONS = {kind: "#ffff00" for kind in CLASSIC_ICONS}
CONTRAST_DARK_ICONS = {kind: "#ffff00" for kind in CLASSIC_ICONS}


_PALETTE_KEYS = (
    "categories", "categories_head", "income", "income_head",
    "expenses", "expenses_head", "wages", "wages_head",
    "bas", "bas_head", "reports", "reports_head",
)


def _palette(categories, categories_head, income, income_head,
             expenses, expenses_head, wages, wages_head,
             bas, bas_head, reports, reports_head):
    """Build a table palette in the canonical key order."""
    return {
        "categories": categories,
        "categories_head": categories_head,
        "income": income,
        "income_head": income_head,
        "expenses": expenses,
        "expenses_head": expenses_head,
        "wages": wages,
        "wages_head": wages_head,
        "bas": bas,
        "bas_head": bas_head,
        "reports": reports,
        "reports_head": reports_head,
    }


def _theme(theme, name, icons, palette, **values):
    """Build a complete theme dict from shared defaults and its colours."""
    data = {
        "name": name,
        "theme": theme,
        "on_accent": "#ffffff",
        "icon_glyph": "#ffffff",
        "icon_ring": "#ffffff",
        "icons": icons,
        "palette": palette,
    }
    data.update(values)
    return data


CLASSIC_LIGHT = _theme(
    "classic", "light", CLASSIC_ICONS,
    _palette(
        "#f7f0e1", "#ecd9b8", "#e8f4ee", "#c3e2d3",
        "#f9ece0", "#efd0b0", "#fbf4dd", "#f5e1a8",
        "#e9eef5", "#c5d4e6", "#edf2ef", "#cddcd5",
    ),
    bg="#efeae0", surface="#ffffff",
    surface_alt="#f7f2e8", text="#24324a",
    muted="#6b6254", border="#d9cfbd",
    border_soft="#e7dfd1", accent="#1f9d78",
    accent_dark="#0a5a46", accent_hover="#0e7359",
    accent_text="#0a5a46", button_bg="#faf6ee",
    button_hover="#e9f3ed", button_pressed="#d6e9df",
    disabled_bg="#efeae0", input_bg="#fffdf8",
    tab_bg="#efe9dc", tab_selected="#fffdf8",
    selected_tab_bg="#24324a", selected_tab_fg="#ffffff",
    selection_bg="#f3dfa4", selection_text="#24324a",
    scroll="#ded4c3", chevron="#24324a",
    chevron_muted="#5f574b", ok="#1b7044",
    bad="#b3261e", warning_bg="#f6e2a8",
    warning_fg="#5e4200", highlight_bg="#f6d56b",
    highlight_fg="#1f2a2a", danger_bg="#b3261e",
    danger_fg="#ffffff", action_open="#2563eb",
    action_edit="#b45309", watermark_start="#0a5a46",
    watermark_mid="#157a5f", watermark_end="#9a6220",
    icon_ring="#fffdf8",
)

CLASSIC_DARK = _theme(
    "classic", "dark", CLASSIC_ICONS,
    _palette(
        "#2c271d", "#3b3222", "#132c24", "#1d4336",
        "#2d211b", "#402e23", "#2c2819", "#3b3520",
        "#1b2430", "#293a50", "#172822", "#234136",
    ),
    bg="#141b22", surface="#1e2731",
    surface_alt="#232d38", text="#e8edf3",
    muted="#9aa8b7", border="#344252",
    border_soft="#2a3644", accent="#3fbf92",
    accent_dark="#1f7d63", accent_hover="#176a55",
    accent_text="#3fbf92", button_bg="#232d38",
    button_hover="#2d3d4a", button_pressed="#1a242e",
    disabled_bg="#1a222b", input_bg="#121920",
    tab_bg="#1a232d", tab_selected="#24313d",
    selected_tab_bg="#3a5067", selected_tab_fg="#ffffff",
    selection_bg="#3a5067", selection_text="#ffffff",
    scroll="#3d4d5e", chevron="#d7e0ea",
    chevron_muted="#a0adbb", ok="#5fd39a",
    bad="#ff8a80", warning_bg="#4b3a16",
    warning_fg="#ffe2a0", highlight_bg="#6b5a1c",
    highlight_fg="#fff8e0", danger_bg="#ff8a80",
    danger_fg="#141b22", action_open="#5aa7ff",
    action_edit="#f0b35a", watermark_start="#2c8f70",
    watermark_mid="#3fbf92", watermark_end="#d8a84a",
    icon_ring="#f4f1e8",
)

EMERALD_LIGHT = _theme(
    "emerald", "light", EMERALD_LIGHT_ICONS,
    _palette(
        "#F5F3E8", "#E8DDBD", "#E9F4EE", "#CBE6D8",
        "#FAF0E4", "#EFD9BD", "#F8F2DC", "#EEDFB0",
        "#EAF0F5", "#CCDAE6", "#ECF3EE", "#CDE1D5",
    ),
    bg="#F4F6F2", surface="#FFFFFF",
    surface_alt="#EEF3EC", text="#15251F",
    muted="#5B6B63", border="#CCD8D0",
    border_soft="#E1E9E3", accent="#0A6B4F",
    accent_dark="#084C39", gold="#C8962E",
    accent_hover="#0A6B4F", accent_text="#084C39",
    button_bg="#F7FAF6", button_hover="#E5F1EB",
    button_pressed="#D3E7DC", disabled_bg="#EDF1EC",
    input_bg="#FFFFFF", tab_bg="#E8EFE9",
    tab_selected="#FFFFFF", selected_tab_bg="#084C39",
    selected_tab_fg="#ffffff", selection_bg="#CBE6D8",
    selection_text="#0C3428", scroll="#C9D7CE",
    chevron="#15251F", chevron_muted="#4E6258",
    ok="#0A6B4F", bad="#B3261E",
    warning_bg="#F6E7BE", warning_fg="#5A4100",
    highlight_bg="#CBE6D8", highlight_fg="#0C3428",
    danger_bg="#B3261E", danger_fg="#ffffff",
    action_open="#0A6B4F", action_edit="#8A6410",
    watermark_start="#084C39", watermark_mid="#0A6B4F",
    watermark_end="#9A6F18", icon_ring="#ffffff",
)

EMERALD_DARK = _theme(
    "emerald", "dark", EMERALD_DARK_ICONS,
    _palette(
        "#24251C", "#333323", "#122C22", "#1B4334",
        "#2B211A", "#3D2E21", "#292719", "#38351F",
        "#16242C", "#243A48", "#14271F", "#1E4032",
    ),
    bg="#0F1A16", surface="#16241E",
    surface_alt="#1C2E26", text="#E8F1EC",
    muted="#9AB0A4", border="#2E4439",
    border_soft="#24362D", accent="#42C494",
    accent_dark="#0A6B4F", gold="#E0B654",
    accent_hover="#085A42", accent_text="#42C494",
    button_bg="#1B2B24", button_hover="#243A30",
    button_pressed="#132119", disabled_bg="#131F1A",
    input_bg="#0C1612", tab_bg="#14231C",
    tab_selected="#1D3128", selected_tab_bg="#0A6B4F",
    selected_tab_fg="#ffffff", selection_bg="#2F5B48",
    selection_text="#FFFFFF", scroll="#375347",
    chevron="#DCEDE4", chevron_muted="#A6BCB0",
    ok="#5FD9A8", bad="#FF8A80",
    warning_bg="#463A15", warning_fg="#FFE2A0",
    highlight_bg="#2F5B48", highlight_fg="#FFFFFF",
    danger_bg="#FF8A80", danger_fg="#1A1110",
    action_open="#42C494", action_edit="#E0B654",
    watermark_start="#2f9a74", watermark_mid="#42C494",
    watermark_end="#E0B654", icon_ring="#eaf4ee",
)

OCEAN_LIGHT = _theme(
    "ocean", "light", OCEAN_LIGHT_ICONS,
    _palette(
        "#eef5f8", "#d3e4ee", "#e8f5f3", "#c3e3df",
        "#f6efe7", "#e8d8c5", "#f1f4e4", "#dde4be",
        "#e9eff8", "#c8d8ec", "#eaf4f4", "#c7e0e1",
    ),
    bg="#eaf2f6", surface="#ffffff",
    surface_alt="#f1f7fa", text="#16324a",
    muted="#567089", border="#bfd4e2",
    border_soft="#d9e6ef", accent="#1677c8",
    accent_dark="#0c4f8c", accent_hover="#1563a8",
    accent_text="#0c4f8c", button_bg="#f4f9fc",
    button_hover="#e2f0f8", button_pressed="#cfe4f2",
    disabled_bg="#e6eef3", input_bg="#ffffff",
    tab_bg="#e2edf4", tab_selected="#ffffff",
    selected_tab_bg="#0c4f8c", selected_tab_fg="#ffffff",
    selection_bg="#c4e3f5", selection_text="#0d2f47",
    scroll="#b8d0df", chevron="#16324a",
    chevron_muted="#4f6d84", ok="#127a5c",
    bad="#b3261e", warning_bg="#f6e7b0",
    warning_fg="#5a4100", highlight_bg="#c4e3f5",
    highlight_fg="#0d2f47", danger_bg="#b3261e",
    danger_fg="#ffffff", action_open="#0c4f8c",
    action_edit="#8a5a10", watermark_start="#0c4f8c",
    watermark_mid="#1563a8", watermark_end="#2b7f8f",
    icon_ring="#ffffff",
)

OCEAN_DARK = _theme(
    "ocean", "dark", OCEAN_DARK_ICONS,
    _palette(
        "#1c2a34", "#283c49", "#102f2c", "#1a4641",
        "#2a251f", "#3b332a", "#252b1e", "#353d29",
        "#15263a", "#213a56", "#122b2e", "#1c4247",
    ),
    bg="#0d1a24", surface="#142532",
    surface_alt="#1a2e3d", text="#e6f0f7",
    muted="#96b0c2", border="#2b4659",
    border_soft="#213848", accent="#4da8e8",
    accent_dark="#1b6ca8", accent_hover="#165a8c",
    accent_text="#4da8e8", button_bg="#193040",
    button_hover="#234156", button_pressed="#102431",
    disabled_bg="#11212c", input_bg="#0a151d",
    tab_bg="#122430", tab_selected="#1b3242",
    selected_tab_bg="#1b6ca8", selected_tab_fg="#ffffff",
    selection_bg="#245a7d", selection_text="#ffffff",
    scroll="#31536a", chevron="#dcecf7",
    chevron_muted="#9fb8ca", ok="#5fd7b3",
    bad="#ff8a80", warning_bg="#483b17",
    warning_fg="#ffe3a0", highlight_bg="#245a7d",
    highlight_fg="#ffffff", danger_bg="#ff8a80",
    danger_fg="#141b22", action_open="#4da8e8",
    action_edit="#e6b450", watermark_start="#2f86c8",
    watermark_mid="#4da8e8", watermark_end="#63b8c9",
    icon_ring="#e6f0f7",
)

SUNSET_LIGHT = _theme(
    "sunset", "light", SUNSET_LIGHT_ICONS,
    _palette(
        "#f7ead9", "#efd5b8", "#eef1df", "#d9dfb8",
        "#f8e3d2", "#edc4a7", "#f9efcf", "#eddca0",
        "#eee7e3", "#d9cbc2", "#f1ede0", "#ddd4bc",
    ),
    bg="#f7eee4", surface="#fffaf4",
    surface_alt="#fbf2e7", text="#3b2318",
    muted="#7a5a48", border="#e3c9b2",
    border_soft="#efdccb", accent="#b4532a",
    accent_dark="#7c3518", accent_hover="#9c4520",
    accent_text="#7c3518", button_bg="#fdf5ec",
    button_hover="#f6e2d1", button_pressed="#edcfb6",
    disabled_bg="#f1e7dc", input_bg="#fffdf9",
    tab_bg="#f0e3d5", tab_selected="#fffaf4",
    selected_tab_bg="#7c3518", selected_tab_fg="#ffffff",
    selection_bg="#f2cfa4", selection_text="#3b2318",
    scroll="#dfc6ae", chevron="#3b2318",
    chevron_muted="#765845", ok="#4f6f2b",
    bad="#a82a1c", warning_bg="#f6dca0",
    warning_fg="#5a3b00", highlight_bg="#f2cfa4",
    highlight_fg="#3b2318", danger_bg="#a82a1c",
    danger_fg="#ffffff", action_open="#7c3518",
    action_edit="#8a5a10", watermark_start="#7c3518",
    watermark_mid="#9c4520", watermark_end="#9a6a1f",
    icon_ring="#fffaf4",
)

SUNSET_DARK = _theme(
    "sunset", "dark", SUNSET_DARK_ICONS,
    _palette(
        "#30231a", "#423023", "#24291a", "#363e24",
        "#33211a", "#493124", "#302919", "#443b22",
        "#292324", "#3d3434", "#242620", "#383a30",
    ),
    bg="#1d1411", surface="#2a1d18",
    surface_alt="#33241d", text="#f4e7dc",
    muted="#c0a28d", border="#4d372b",
    border_soft="#3d2c23", accent="#e08a54",
    accent_dark="#9c5228", accent_hover="#7f421f",
    accent_text="#e08a54", button_bg="#33241d",
    button_hover="#453026", button_pressed="#221713",
    disabled_bg="#251a15", input_bg="#17100d",
    tab_bg="#281c16", tab_selected="#3a2921",
    selected_tab_bg="#9c5228", selected_tab_fg="#ffffff",
    selection_bg="#7a4a31", selection_text="#ffffff",
    scroll="#5c4133", chevron="#f0dfd2",
    chevron_muted="#c4a894", ok="#a8cf72",
    bad="#ff8f7a", warning_bg="#4b3515",
    warning_fg="#ffe0a0", highlight_bg="#7a4a31",
    highlight_fg="#ffffff", danger_bg="#ff8f7a",
    danger_fg="#1d1411", action_open="#e08a54",
    action_edit="#f0c060", watermark_start="#b4582c",
    watermark_mid="#e08a54", watermark_end="#e0b654",
    icon_ring="#f4e7dc",
)

VIOLET_LIGHT = _theme(
    "violet", "light", VIOLET_LIGHT_ICONS,
    _palette(
        "#f1eef8", "#dfd8ef", "#e9f3ee", "#cfe5d9",
        "#f8ece6", "#ecd3c3", "#f7f1df", "#eadfbf",
        "#ebedf8", "#d2d7ee", "#eef1f3", "#d5dde2",
    ),
    bg="#eeecf6", surface="#ffffff",
    surface_alt="#f5f3fb", text="#262238",
    muted="#686280", border="#d1cbe3",
    border_soft="#e4dff0", accent="#6b4bc4",
    accent_dark="#49318f", gold="#b88a1e",
    accent_hover="#5b3db0", accent_text="#49318f",
    button_bg="#f7f5fc", button_hover="#ebe6f8",
    button_pressed="#ddd5f2", disabled_bg="#e9e6f1",
    input_bg="#fdfcff", tab_bg="#e7e2f2",
    tab_selected="#ffffff", selected_tab_bg="#49318f",
    selected_tab_fg="#ffffff", selection_bg="#d9cdf4",
    selection_text="#231b3f", scroll="#c9c0dd",
    chevron="#262238", chevron_muted="#625b79",
    ok="#276e4b", bad="#b3261e",
    warning_bg="#f4e3ae", warning_fg="#5a4000",
    highlight_bg="#d9cdf4", highlight_fg="#231b3f",
    danger_bg="#b3261e", danger_fg="#ffffff",
    action_open="#49318f", action_edit="#8a6410",
    watermark_start="#49318f", watermark_mid="#6b4bc4",
    watermark_end="#9a7318", icon_ring="#ffffff",
)

VIOLET_DARK = _theme(
    "violet", "dark", VIOLET_DARK_ICONS,
    _palette(
        "#262232", "#363044", "#152c25", "#224337",
        "#2d211d", "#402f28", "#2c281b", "#3d3724",
        "#1c2036", "#2b3252", "#182427", "#27383c",
    ),
    bg="#15131f", surface="#1f1c2d",
    surface_alt="#272336", text="#ece9f6",
    muted="#aaa3c0", border="#3b3552",
    border_soft="#2e2941", accent="#9d80eb",
    accent_dark="#5d44a8", gold="#e0b64c",
    accent_hover="#4d368f", accent_text="#9d80eb",
    button_bg="#282438", button_hover="#35304a",
    button_pressed="#1a1726", disabled_bg="#1b1827",
    input_bg="#12101a", tab_bg="#1c1929",
    tab_selected="#2b263d", selected_tab_bg="#5d44a8",
    selected_tab_fg="#ffffff", selection_bg="#4b3f78",
    selection_text="#ffffff", scroll="#453e5d",
    chevron="#e6e1f5", chevron_muted="#b0a9c6",
    ok="#68d39b", bad="#ff8a80",
    warning_bg="#473a17", warning_fg="#ffe2a0",
    highlight_bg="#4b3f78", highlight_fg="#ffffff",
    danger_bg="#ff8a80", danger_fg="#15131f",
    action_open="#9d80eb", action_edit="#e0b64c",
    watermark_start="#7a5fd0", watermark_mid="#9d80eb",
    watermark_end="#e0b64c", icon_ring="#ece9f6",
)


ROSE_LIGHT = _theme(
    "rose", "light", ROSE_LIGHT_ICONS,
    _palette(
        "#fae9ef", "#f0ccd8", "#e9f4ee", "#cbe6d8",
        "#faeee5", "#f0d4c2", "#faf2dd", "#f0e0b0",
        "#f5e9ef", "#dfc6d2", "#f0f4f1", "#d4e4dc",
    ),
    bg="#f8edf0", surface="#fffafb",
    surface_alt="#fcf3f5", text="#3a1f2b",
    muted="#755060", border="#e5cad4",
    border_soft="#f0dfe5", accent="#b33b68",
    accent_dark="#7c2847", accent_hover="#973256",
    accent_text="#7c2847", button_bg="#fff7f9",
    button_hover="#f7e3ea", button_pressed="#efd0db",
    disabled_bg="#f2e7eb", input_bg="#fffdfe",
    tab_bg="#f4e4ea", tab_selected="#fffafb",
    selected_tab_bg="#7c2847", selected_tab_fg="#ffffff",
    selection_bg="#f4c7d8", selection_text="#3a1f2b",
    scroll="#ddc0cb", chevron="#3a1f2b",
    chevron_muted="#735563", ok="#226b4b",
    bad="#b3261e", warning_bg="#f8e3a8",
    warning_fg="#5a4000", highlight_bg="#f6d0de",
    highlight_fg="#3a1f2b", danger_bg="#b3261e",
    danger_fg="#ffffff", action_open="#7c2847",
    action_edit="#8a5a10", watermark_start="#7c2847",
    watermark_mid="#a83b62", watermark_end="#a06a1a",
    icon_ring="#fffafb",
)

ROSE_DARK = _theme(
    "rose", "dark", ROSE_DARK_ICONS,
    _palette(
        "#30202a", "#43303c", "#1a2c24", "#274237",
        "#33221f", "#49312b", "#30281c", "#443a27",
        "#2b2030", "#43314a", "#282326", "#3d3337",
    ),
    bg="#1a1216", surface="#261a20",
    surface_alt="#312229", text="#f7e9ee",
    muted="#c7a4b3", border="#4d3440",
    border_soft="#3b2832", accent="#f07ca4",
    accent_dark="#a53d62", accent_hover="#8a3152",
    accent_text="#f07ca4", button_bg="#2d1f26",
    button_hover="#3d2933", button_pressed="#1f151a",
    disabled_bg="#22181d", input_bg="#130e11",
    tab_bg="#22171c", tab_selected="#33242b",
    selected_tab_bg="#a53d62", selected_tab_fg="#ffffff",
    selection_bg="#6b3349", selection_text="#ffffff",
    scroll="#5b3e4c", chevron="#f5e3ea",
    chevron_muted="#c7a4b3", ok="#6fd39a",
    bad="#ff8a80", warning_bg="#4b3a16",
    warning_fg="#ffe2a0", highlight_bg="#6b3349",
    highlight_fg="#ffffff", danger_bg="#ff8a80",
    danger_fg="#1a1114", action_open="#f07ca4",
    action_edit="#e6b450", watermark_start="#c95a82",
    watermark_mid="#f07ca4", watermark_end="#e0b654",
    icon_ring="#f7e9ee",
)

FOREST_LIGHT = _theme(
    "forest", "light", FOREST_LIGHT_ICONS,
    _palette(
        "#f0f5ec", "#dfe8d5", "#e8f4ee", "#c9e3d5",
        "#f7eee3", "#ead8c2", "#f4efd8", "#e3d9ae",
        "#eaf0e9", "#cedacb", "#edf3ee", "#d2e0d4",
    ),
    bg="#eef4ec", surface="#ffffff",
    surface_alt="#f4f8f1", text="#1c2b1f",
    muted="#536556", border="#c6d8c8",
    border_soft="#dbe8dc", accent="#2f7d4f",
    accent_dark="#1f5a39", accent_hover="#276a45",
    accent_text="#1f5a39", button_bg="#f6faf3",
    button_hover="#e4f0e4", button_pressed="#d1e5d3",
    disabled_bg="#e8efe6", input_bg="#fdfefb",
    tab_bg="#e6f0e3", tab_selected="#ffffff",
    selected_tab_bg="#1f5a39", selected_tab_fg="#ffffff",
    selection_bg="#cfe5cf", selection_text="#16301e",
    scroll="#c0d3c0", chevron="#1c2b1f",
    chevron_muted="#4d6150", ok="#1f5a39",
    bad="#b3261e", warning_bg="#f6e6ad",
    warning_fg="#554000", highlight_bg="#cfe5cf",
    highlight_fg="#16301e", danger_bg="#b3261e",
    danger_fg="#ffffff", action_open="#1f5a39",
    action_edit="#8a6410", watermark_start="#1f5a39",
    watermark_mid="#2f7d4f", watermark_end="#a67c1a",
    icon_ring="#ffffff",
)

FOREST_DARK = _theme(
    "forest", "dark", FOREST_DARK_ICONS,
    _palette(
        "#1f2a1e", "#303d2d", "#12291e", "#1c3e2d",
        "#2d241b", "#403325", "#29291a", "#3a3823",
        "#172522", "#263b37", "#15251c", "#214131",
    ),
    bg="#101a13", surface="#17261c",
    surface_alt="#1e3125", text="#e8f2ea",
    muted="#9fb5a4", border="#31503c",
    border_soft="#263e2e", accent="#5cc98a",
    accent_dark="#246b43", accent_hover="#1d5737",
    accent_text="#5cc98a", button_bg="#1d2e22",
    button_hover="#294131", button_pressed="#152219",
    disabled_bg="#18261c", input_bg="#0c140e",
    tab_bg="#142219", tab_selected="#203629",
    selected_tab_bg="#246b43", selected_tab_fg="#ffffff",
    selection_bg="#365c45", selection_text="#ffffff",
    scroll="#3d5b47", chevron="#e0eee3",
    chevron_muted="#a6bfa9", ok="#6fd39a",
    bad="#ff8a80", warning_bg="#4b3b16",
    warning_fg="#ffe2a0", highlight_bg="#365c45",
    highlight_fg="#ffffff", danger_bg="#ff8a80",
    danger_fg="#101a13", action_open="#5cc98a",
    action_edit="#e0b654", watermark_start="#3f9a6b",
    watermark_mid="#5cc98a", watermark_end="#c9b04a",
    icon_ring="#e8f2ea",
)

NORD_LIGHT = _theme(
    "nord", "light", NORD_LIGHT_ICONS,
    _palette(
        "#eaf0f6", "#d0dce8", "#e8f4ee", "#cae2d6",
        "#f7ede5", "#e8d6c7", "#f2f3e1", "#e0e2ba",
        "#e9eef6", "#cbd7e8", "#eaf1f4", "#cbdde4",
    ),
    bg="#eef1f5", surface="#ffffff",
    surface_alt="#f5f7fa", text="#242c38",
    muted="#546070", border="#ccd3dd",
    border_soft="#dfe5ed", accent="#3b6f9e",
    accent_dark="#2b5278", accent_hover="#335f88",
    accent_text="#2b5278", button_bg="#f6f8fb",
    button_hover="#e6edf4", button_pressed="#d5e1ec",
    disabled_bg="#e8edf2", input_bg="#fdfeff",
    tab_bg="#e5ebf2", tab_selected="#ffffff",
    selected_tab_bg="#2b5278", selected_tab_fg="#ffffff",
    selection_bg="#cfe0f0", selection_text="#1b2a3a",
    scroll="#c1ccd9", chevron="#242c38",
    chevron_muted="#4d5868", ok="#2f6f4f",
    bad="#b3261e", warning_bg="#f5e5b0",
    warning_fg="#554000", highlight_bg="#cfe0f0",
    highlight_fg="#1b2a3a", danger_bg="#b3261e",
    danger_fg="#ffffff", action_open="#2b5278",
    action_edit="#8a5a10", watermark_start="#2b5278",
    watermark_mid="#3b6f9e", watermark_end="#5f7f9e",
    icon_ring="#ffffff",
)

NORD_DARK = _theme(
    "nord", "dark", NORD_DARK_ICONS,
    _palette(
        "#1f2a36", "#2e3b4a", "#182c29", "#23413c",
        "#2d2620", "#3f342a", "#272c22", "#383e2b",
        "#1a2636", "#2b3d54", "#1a2b30", "#294048",
    ),
    bg="#12171e", surface="#1a212b",
    surface_alt="#222b37", text="#e6edf5",
    muted="#9eacbd", border="#354253",
    border_soft="#2a3543", accent="#7db2dd",
    accent_dark="#2c5f8a", accent_hover="#244e72",
    accent_text="#7db2dd", button_bg="#202a36",
    button_hover="#2c3948", button_pressed="#18202a",
    disabled_bg="#1b232d", input_bg="#0d1218",
    tab_bg="#17202a", tab_selected="#253341",
    selected_tab_bg="#2c5f8a", selected_tab_fg="#ffffff",
    selection_bg="#35556f", selection_text="#ffffff",
    scroll="#3c4d60", chevron="#dce8f4",
    chevron_muted="#a3b3c4", ok="#6fd3a0",
    bad="#ff8a80", warning_bg="#4a3a16",
    warning_fg="#ffe2a0", highlight_bg="#35556f",
    highlight_fg="#ffffff", danger_bg="#ff8a80",
    danger_fg="#12171e", action_open="#7db2dd",
    action_edit="#e0b654", watermark_start="#4e88b8",
    watermark_mid="#7db2dd", watermark_end="#a8bdd2",
    icon_ring="#e6edf5",
)

AMBER_LIGHT = _theme(
    "amber", "light", AMBER_LIGHT_ICONS,
    _palette(
        "#f9f0dd", "#efdcb8", "#eaf4e8", "#cde4cf",
        "#f9e8d7", "#edd1b3", "#f9f3d8", "#efe2aa",
        "#f0ece2", "#ddcfb4", "#f2f0e2", "#dfd6b8",
    ),
    bg="#f7f0df", surface="#fffdf6",
    surface_alt="#fbf6e8", text="#3a2c14",
    muted="#6f5f40", border="#e0cfae",
    border_soft="#efe3c8", accent="#a86a12",
    accent_dark="#7a4b0c", accent_hover="#905a10",
    accent_text="#7a4b0c", button_bg="#fdf8ed",
    button_hover="#f6e9cf", button_pressed="#ecd9b2",
    disabled_bg="#f2ead9", input_bg="#fffdf8",
    tab_bg="#f0e7d2", tab_selected="#fffdf6",
    selected_tab_bg="#7a4b0c", selected_tab_fg="#ffffff",
    selection_bg="#f2d79a", selection_text="#3a2c14",
    scroll="#ddccaa", chevron="#3a2c14",
    chevron_muted="#6b5b3d", ok="#2c724c",
    bad="#b3261e", warning_bg="#f8e3a0",
    warning_fg="#553b00", highlight_bg="#f2d79a",
    highlight_fg="#3a2c14", danger_bg="#b3261e",
    danger_fg="#ffffff", action_open="#7a4b0c",
    action_edit="#8a5a10", watermark_start="#7a4b0c",
    watermark_mid="#a86a12", watermark_end="#8a6410",
    icon_ring="#fffdf6",
)

AMBER_DARK = _theme(
    "amber", "dark", AMBER_DARK_ICONS,
    _palette(
        "#332a1a", "#463a25", "#1a2b20", "#284234",
        "#35251b", "#4b3524", "#332d1b", "#463f24",
        "#28251f", "#3b352d", "#24251e", "#38382e",
    ),
    bg="#1a150d", surface="#261f13",
    surface_alt="#32291a", text="#f5ecd8",
    muted="#c4b393", border="#4c3e26",
    border_soft="#3a2f1d", accent="#e0a83a",
    accent_dark="#80560f", accent_hover="#6b470c",
    accent_text="#e0a83a", button_bg="#2c2416",
    button_hover="#3d3220", button_pressed="#211b10",
    disabled_bg="#231d12", input_bg="#130f09",
    tab_bg="#211b11", tab_selected="#342b1a",
    selected_tab_bg="#80560f", selected_tab_fg="#ffffff",
    selection_bg="#6b4f20", selection_text="#ffffff",
    scroll="#59472b", chevron="#f2e6cb",
    chevron_muted="#c4b393", ok="#6fd39a",
    bad="#ff8a80", warning_bg="#4b3a16",
    warning_fg="#ffe2a0", highlight_bg="#6b4f20",
    highlight_fg="#ffffff", danger_bg="#ff8a80",
    danger_fg="#1a150d", action_open="#e0a83a",
    action_edit="#e0b654", watermark_start="#c78a22",
    watermark_mid="#e0a83a", watermark_end="#e6c05a",
    icon_ring="#f5ecd8",
)

CONTRAST_LIGHT = _theme(
    "contrast", "light", CONTRAST_LIGHT_ICONS,
    _palette(
        "#ffffff", "#ffff00", "#ffffff", "#fff7a8",
        "#ffffff", "#ffe9a8", "#ffffff", "#fff2a8",
        "#ffffff", "#ffffc0", "#ffffff", "#ffffc0",
    ),
    bg="#ffffff", surface="#ffffff",
    surface_alt="#fffbe0", text="#000000",
    muted="#000000", border="#000000",
    border_soft="#000000", accent="#000000",
    accent_dark="#000000", accent_hover="#222222",
    accent_text="#000000", button_bg="#ffffff",
    button_hover="#ffff00", button_pressed="#ffd800",
    disabled_bg="#e6e6e6", input_bg="#ffffff",
    tab_bg="#ffffff", tab_selected="#ffff00",
    selected_tab_bg="#000000", selected_tab_fg="#ffffff",
    selection_bg="#ffff00", selection_text="#000000",
    scroll="#000000", chevron="#000000",
    chevron_muted="#000000", ok="#006400",
    bad="#b00000", warning_bg="#ffff00",
    warning_fg="#000000", highlight_bg="#ffff00",
    highlight_fg="#000000", danger_bg="#b00000",
    danger_fg="#ffffff", action_open="#000000",
    action_edit="#000000", watermark_start="#000000",
    watermark_mid="#000000", watermark_end="#333333",
    icon_glyph="#000000", icon_ring="#000000",
)

CONTRAST_DARK = _theme(
    "contrast", "dark", CONTRAST_DARK_ICONS,
    _palette(
        "#000000", "#333300", "#000000", "#232300",
        "#000000", "#2e2200", "#000000", "#2e2a00",
        "#000000", "#222233", "#000000", "#222233",
    ),
    bg="#000000", surface="#000000",
    surface_alt="#141400", text="#ffffff",
    muted="#ffffff", border="#ffffff",
    border_soft="#ffffff", accent="#ffff00",
    accent_dark="#ffff00", accent_hover="#e6e600",
    accent_text="#ffff00", on_accent="#000000",
    button_bg="#000000", button_hover="#333300",
    button_pressed="#555500", disabled_bg="#222222",
    input_bg="#000000", tab_bg="#000000",
    tab_selected="#333300", selected_tab_bg="#ffff00",
    selected_tab_fg="#000000", selection_bg="#ffff00",
    selection_text="#000000", scroll="#ffffff",
    chevron="#ffffff", chevron_muted="#ffffff",
    ok="#00ff66", bad="#ff6666",
    warning_bg="#ffff00", warning_fg="#000000",
    highlight_bg="#ffff00", highlight_fg="#000000",
    danger_bg="#ff6666", danger_fg="#000000",
    action_open="#ffff00", action_edit="#ffff00",
    watermark_start="#ffffff", watermark_mid="#ffff00",
    watermark_end="#ffff00", icon_glyph="#000000", icon_ring="#000000",
)

LIGHT = CLASSIC_LIGHT
DARK = CLASSIC_DARK
THEMES = {"light": LIGHT, "dark": DARK}

COLOR_THEMES = {
    "classic": {"light": CLASSIC_LIGHT, "dark": CLASSIC_DARK},
    "emerald": {"light": EMERALD_LIGHT, "dark": EMERALD_DARK},
    "ocean": {"light": OCEAN_LIGHT, "dark": OCEAN_DARK},
    "sunset": {"light": SUNSET_LIGHT, "dark": SUNSET_DARK},
    "violet": {"light": VIOLET_LIGHT, "dark": VIOLET_DARK},
    "rose": {"light": ROSE_LIGHT, "dark": ROSE_DARK},
    "forest": {"light": FOREST_LIGHT, "dark": FOREST_DARK},
    "nord": {"light": NORD_LIGHT, "dark": NORD_DARK},
    "amber": {"light": AMBER_LIGHT, "dark": AMBER_DARK},
    "contrast": {"light": CONTRAST_LIGHT, "dark": CONTRAST_DARK},
}
# Older code/tests may refer to combined colour palettes by this name.
THEME_PALETTES = COLOR_THEMES

THEME_LABELS = {
    "classic": "Classic (default)",
    "emerald": "Emerald \u2014 green & gold",
    "ocean": "Ocean \u2014 blue & teal",
    "sunset": "Sunset \u2014 warm amber & terracotta",
    "violet": "Violet \u2014 purple & slate with gold",
    "rose": "Rose \u2014 blush & berry",
    "forest": "Forest \u2014 pine & moss",
    "nord": "Nord \u2014 frost & graphite",
    "amber": "Amber \u2014 honey & sand",
    "contrast": "High Contrast \u2014 black, white & yellow",
}

# Older combined `layout` settings values and how they map to the split
# colour theme + layout metrics.
LEGACY_LAYOUT_THEMES = {
    "emerald": ("emerald", "classic"),
    "ocean": ("ocean", "classic"),
    "sunset": ("sunset", "classic"),
    "violet": ("violet", "classic"),
    "contrast": ("contrast", "classic"),
    "compact": ("classic", "compact"),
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
        "border_width": 1,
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
        "border_width": 1,
    },
    "spacious": {
        "layout": "spacious",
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
        "border_width": 1,
    },
}

LAYOUT_LABELS = {
    "classic": "Classic (default)",
    "compact": "Compact \u2014 denser, smaller text",
    "spacious": "Spacious \u2014 roomier padding and larger text",
}

UI_STYLES = {
    "rounded": {
        "label": "Rounded",
        "description": "Soft rounded corners and standard borders (default)",
    },
    "flat": {
        "label": "Flat",
        "description": "Small corners and minimal surfaces",
    },
    "sharp": {
        "label": "Sharp",
        "description": "Square corners with slightly tighter padding",
    },
    "outlined": {
        "label": "Outlined",
        "description": "Larger rounded corners with stronger borders",
    },
}

CURRENT = "light"
CURRENT_THEME = "classic"
CURRENT_LAYOUT = "classic"
CURRENT_UI_STYLE = "rounded"


def set_theme(name):
    """Set the light/dark mode (kept for backwards compatibility)."""
    global CURRENT
    CURRENT = name if name in THEMES else "light"
    return CURRENT


def set_color_theme(name):
    """Choose the colour scheme independently of layout and mode."""
    global CURRENT_THEME
    CURRENT_THEME = name if name in COLOR_THEMES else "classic"
    return CURRENT_THEME


def color_theme_name():
    return CURRENT_THEME


def color_theme_names():
    return list(COLOR_THEMES.keys())


def set_layout(name):
    """Choose layout metrics independently of the colour scheme."""
    global CURRENT_LAYOUT
    CURRENT_LAYOUT = name if name in LAYOUT_METRICS else "classic"
    return CURRENT_LAYOUT


def layout_name():
    return CURRENT_LAYOUT


def layout_names():
    return list(LAYOUT_METRICS.keys())


def set_ui_style(name):
    global CURRENT_UI_STYLE
    CURRENT_UI_STYLE = name if name in UI_STYLES else "rounded"
    return CURRENT_UI_STYLE


def ui_style_name():
    return CURRENT_UI_STYLE


def ui_style_names():
    return list(UI_STYLES.keys())


def metrics(layout=None):
    key = layout if layout in LAYOUT_METRICS else CURRENT_LAYOUT
    m = dict(LAYOUT_METRICS.get(key, LAYOUT_METRICS["classic"]))
    m.setdefault("border_width", 1)
    style = CURRENT_UI_STYLE if CURRENT_UI_STYLE in UI_STYLES else "rounded"
    if style == "flat":
        m.update({
            "radius": 4,
            "radius_small": 3,
            "radius_large": 5,
            "banner_radius": 3,
            "card_radius": 5,
        })
    elif style == "sharp":
        m.update({
            "radius": 1,
            "radius_small": 1,
            "radius_large": 2,
            "banner_radius": 1,
            "card_radius": 2,
            "pad": max(2, m.get("pad", 5) - 1),
            "pad_h": max(6, m.get("pad_h", 12) - 2),
            "page_margin": max(2, m.get("page_margin", 8) - 2),
            "card_pad_h": max(8, m.get("card_pad_h", 14) - 2),
            "card_pad_v": max(6, m.get("card_pad_v", 12) - 2),
            "card_spacing": max(2, m.get("card_spacing", 7) - 1),
        })
    elif style == "outlined":
        m.update({
            "radius": 12,
            "radius_small": 10,
            "radius_large": 14,
            "banner_radius": 10,
            "card_radius": 14,
            "border_width": 2,
        })
    return m


def colors(name=None):
    """Current palette, or the classic light/dark palette by explicit mode.

    Passing ``"light"`` or ``"dark"`` returns the classic palette for that
    mode, matching the long-standing file-dialog behaviour.
    """
    if name in THEMES:
        return THEMES[name]
    scheme = COLOR_THEMES.get(CURRENT_THEME, COLOR_THEMES["classic"])
    return scheme.get(CURRENT, CLASSIC_LIGHT)


def palette(name=None):
    return colors(name)["palette"]


def is_dark(name=None):
    return colors(name)["name"] == "dark"


def toggle_name(name=None):
    return "light" if is_dark(name) else "dark"


def migrate_legacy_layout(saved_layout, saved_theme=None):
    """Map older combined layout settings to (colour_theme, layout).

    Older builds stored emerald/ocean/sunset/violet/contrast in the single
    ``layout`` setting along with the light/dark mode in ``theme``. This keeps
    the user's colour preference while moving density to the layout setting.
    """
    layout = str(saved_layout or "classic").strip().lower()
    if layout in COLOR_THEMES and layout != "classic":
        # New split settings never write these values into layout, so seeing
        # one means it came from an older combined setting.
        return LEGACY_LAYOUT_THEMES.get(layout, (layout, "classic"))
    if layout == "compact":
        return "classic", "compact"
    if layout in LAYOUT_METRICS:
        return (saved_theme if saved_theme in COLOR_THEMES else "classic"), layout
    return (saved_theme if saved_theme in COLOR_THEMES else "classic"), "classic"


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
        f" border: none; border-right: {m['border_width']}px solid {c['border']};"
        " font-weight: 600; }"
        "QTableCornerButton::section {"
        f" background-color: {head}; border: none; }}"
    )


def banner_style(bg_key="bas_head", fg=None, size=15, fallback=None):
    """QSS for a titled banner label using a table palette key."""
    c = colors()
    m = metrics()
    bg = palette().get(bg_key, fallback if fallback is not None else bg_key)
    fg = fg or c["text"]
    scaled = max(8, int(round(size * m["font_scale"])))
    return (f"QLabel {{ background-color: {bg}; color: {fg}; font-size: {scaled}px;"
            f" font-weight: 600; padding: {m['banner_padding']};"
            f" border-radius: {m['banner_radius']}px; }}")


def action_colors(on_selection=False):
    """Semantic colours for row actions (open, done, edit, delete).

    On a selected row the cell background is ``selection_bg`` (yellow in
    High Contrast), so use ``selection_text`` to keep every action icon
    readable instead of yellow-on-yellow or white-on-yellow.
    """
    c = colors()
    if on_selection:
        ink = c["selection_text"]
        return {"open": ink, "done": ink, "edit": ink, "delete": ink}
    return {
        "open": c["action_open"],
        "done": c["ok"],
        "edit": c["action_edit"],
        "delete": c["bad"],
    }


def label_style(color_key, weight=None, size=None):
    """QSS declaration fragment for a themed text colour, weight and size."""
    parts = [f"color:{colors()[color_key]}"]
    if weight is not None:
        parts.append(f"font-weight:{weight}")
    if size is not None:
        parts.append(f"font-size:{size}px")
    return "; ".join(parts)
