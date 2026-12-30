"""Application colour themes, layouts and UI styles.

Colour themes and layouts are independent:

  * Colour themes: classic (the original look), emerald, ocean, sunset,
    violet and contrast (accessible black/white/yellow high contrast). Every
    colour theme has a full light and dark variant.
  * Layouts: classic (original spacing), compact (denser controls and smaller
    text) and spacious (roomier padding, larger radii and text). A layout only
    changes metrics, never colours.
  * UI styles: rounded, flat, sharp and outlined overlay radii and borders on
    top of the active layout.

The light/dark mode is independent of both. Widgets ask this module for
colours and metrics instead of hard-coding them, so switching colour theme,
layout, UI style or light/dark is just a restyle.
"""

CLASSIC_ICONS = {
    "categories": "#b87a2f",
    "income": "#1f9d78",
    "expenses": "#a8552b",
    "wages": "#a67c1a",
    "bas": "#24324a",
    "reports": "#33486b",
    "worksheets": "#0a5a46",
    "calculator": "#d8974a",
    "help": "#9c7714",
    "health": "#2b7f8f",
}

EMERALD_LIGHT_ICONS = {
    "categories": "#8A6410",
    "income": "#0A6B4F",
    "expenses": "#A8552B",
    "wages": "#9A7314",
    "bas": "#1F4D3C",
    "reports": "#2E6B56",
    "worksheets": "#084C39",
    "calculator": "#8A6410",
    "help": "#6B5710",
    "health": "#2B7F8F",
}

EMERALD_DARK_ICONS = {
    "categories": "#9A7314",
    "income": "#1B8A63",
    "expenses": "#B05A2E",
    "wages": "#A67C1A",
    "bas": "#2B4D6B",
    "reports": "#2E7F66",
    "worksheets": "#0A6B4F",
    "calculator": "#9A7314",
    "help": "#8A6D14",
    "health": "#2B8A9A",
}

OCEAN_LIGHT_ICONS = {
    "categories": "#3A6EA5",
    "income": "#127a5c",
    "expenses": "#a8552b",
    "wages": "#9a7b1a",
    "bas": "#16324a",
    "reports": "#2b5f8a",
    "worksheets": "#0c4f8c",
    "calculator": "#2b7f8f",
    "help": "#4f6d84",
    "health": "#2b7f8f",
}

OCEAN_DARK_ICONS = {
    "categories": "#3d78b5",
    "income": "#2a9478",
    "expenses": "#b8613f",
    "wages": "#a88a1e",
    "bas": "#2b4f6e",
    "reports": "#3b78a8",
    "worksheets": "#1b6ca8",
    "calculator": "#2b8a9a",
    "help": "#6f8fa8",
    "health": "#3a9aad",
}

SUNSET_LIGHT_ICONS = {
    "categories": "#a8552b",
    "income": "#5a7d32",
    "expenses": "#b4532a",
    "wages": "#9a6f1a",
    "bas": "#4d3225",
    "reports": "#8a5a36",
    "worksheets": "#8a3f1c",
    "calculator": "#a8702a",
    "help": "#7a5a14",
    "health": "#2b7f8f",
}

SUNSET_DARK_ICONS = {
    "categories": "#a85f35",
    "income": "#6b8f3a",
    "expenses": "#c06a45",
    "wages": "#b08a24",
    "bas": "#6b4a3a",
    "reports": "#9a6a42",
    "worksheets": "#b0532a",
    "calculator": "#b87a2f",
    "help": "#a0802a",
    "health": "#3a9aad",
}

VIOLET_LIGHT_ICONS = {
    "categories": "#8a6410",
    "income": "#2c7a54",
    "expenses": "#a8552b",
    "wages": "#9a7314",
    "bas": "#2e2a4a",
    "reports": "#5b4a8a",
    "worksheets": "#49318f",
    "calculator": "#8f6f1a",
    "help": "#625b79",
    "health": "#2b7f8f",
}

VIOLET_DARK_ICONS = {
    "categories": "#a88222",
    "income": "#3f9a6f",
    "expenses": "#b8613f",
    "wages": "#b08a24",
    "bas": "#4b4570",
    "reports": "#6f5ea5",
    "worksheets": "#6b50b8",
    "calculator": "#9a7a1e",
    "help": "#8f88a8",
    "health": "#3a9aad",
}

CONTRAST_LIGHT_ICONS = {kind: "#000000" for kind in CLASSIC_ICONS}
CONTRAST_DARK_ICONS = {kind: "#ffff00" for kind in CLASSIC_ICONS}


CLASSIC_LIGHT = {
    "name": "light",
    "theme": "classic",
    "bg": "#efeae0",
    "surface": "#ffffff",
    "surface_alt": "#f7f2e8",
    "text": "#24324a",
    "muted": "#6b6254",
    "border": "#d9cfbd",
    "border_soft": "#e7dfd1",
    "accent": "#1f9d78",
    "accent_dark": "#0a5a46",
    "accent_hover": "#0e7359",
    "accent_text": "#0a5a46",
    "on_accent": "#ffffff",
    "button_bg": "#faf6ee",
    "button_hover": "#e9f3ed",
    "button_pressed": "#d6e9df",
    "disabled_bg": "#efeae0",
    "input_bg": "#fffdf8",
    "tab_bg": "#efe9dc",
    "tab_selected": "#fffdf8",
    "selected_tab_bg": "#24324a",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#f3dfa4",
    "selection_text": "#24324a",
    "scroll": "#ded4c3",
    "chevron": "#24324a",
    "chevron_muted": "#5f574b",
    "ok": "#1b7044",
    "bad": "#b3261e",
    "warning_bg": "#f6e2a8",
    "warning_fg": "#5e4200",
    "highlight_bg": "#f6d56b",
    "highlight_fg": "#1f2a2a",
    "danger_bg": "#b3261e",
    "danger_fg": "#ffffff",
    "action_open": "#2563eb",
    "action_edit": "#b45309",
    "watermark_start": "#0a5a46",
    "watermark_mid": "#157a5f",
    "watermark_end": "#9a6220",
    "icon_glyph": "#ffffff",
    "icons": dict(CLASSIC_ICONS),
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
    "theme": "classic",
    "bg": "#141b22",
    "surface": "#1e2731",
    "surface_alt": "#232d38",
    "text": "#e8edf3",
    "muted": "#9aa8b7",
    "border": "#344252",
    "border_soft": "#2a3644",
    "accent": "#3fbf92",
    "accent_dark": "#1f7d63",
    "accent_hover": "#176a55",
    "accent_text": "#3fbf92",
    "on_accent": "#ffffff",
    "button_bg": "#232d38",
    "button_hover": "#2d3d4a",
    "button_pressed": "#1a242e",
    "disabled_bg": "#1a222b",
    "input_bg": "#121920",
    "tab_bg": "#1a232d",
    "tab_selected": "#24313d",
    "selected_tab_bg": "#3a5067",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#3a5067",
    "selection_text": "#ffffff",
    "scroll": "#3d4d5e",
    "chevron": "#d7e0ea",
    "chevron_muted": "#a0adbb",
    "ok": "#5fd39a",
    "bad": "#ff8a80",
    "warning_bg": "#4b3a16",
    "warning_fg": "#ffe2a0",
    "highlight_bg": "#6b5a1c",
    "highlight_fg": "#fff8e0",
    "danger_bg": "#ff8a80",
    "danger_fg": "#141b22",
    "action_open": "#5aa7ff",
    "action_edit": "#f0b35a",
    "watermark_start": "#2c8f70",
    "watermark_mid": "#3fbf92",
    "watermark_end": "#d8a84a",
    "icon_glyph": "#ffffff",
    "icons": dict(CLASSIC_ICONS),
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
    "theme": "emerald",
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
    "accent_hover": "#0A6B4F",
    "accent_text": "#084C39",
    "on_accent": "#ffffff",
    "button_bg": "#F7FAF6",
    "button_hover": "#E5F1EB",
    "button_pressed": "#D3E7DC",
    "disabled_bg": "#EDF1EC",
    "input_bg": "#FFFFFF",
    "tab_bg": "#E8EFE9",
    "tab_selected": "#FFFFFF",
    "selected_tab_bg": "#084C39",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#CBE6D8",
    "selection_text": "#0C3428",
    "scroll": "#C9D7CE",
    "chevron": "#15251F",
    "chevron_muted": "#4E6258",
    "ok": "#0A6B4F",
    "bad": "#B3261E",
    "warning_bg": "#F6E7BE",
    "warning_fg": "#5A4100",
    "highlight_bg": "#CBE6D8",
    "highlight_fg": "#0C3428",
    "danger_bg": "#B3261E",
    "danger_fg": "#ffffff",
    "action_open": "#0A6B4F",
    "action_edit": "#8A6410",
    "watermark_start": "#084C39",
    "watermark_mid": "#0A6B4F",
    "watermark_end": "#9A6F18",
    "icon_glyph": "#ffffff",
    "icons": dict(EMERALD_LIGHT_ICONS),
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
    "theme": "emerald",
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
    "accent_hover": "#085A42",
    "accent_text": "#42C494",
    "on_accent": "#ffffff",
    "button_bg": "#1B2B24",
    "button_hover": "#243A30",
    "button_pressed": "#132119",
    "disabled_bg": "#131F1A",
    "input_bg": "#0C1612",
    "tab_bg": "#14231C",
    "tab_selected": "#1D3128",
    "selected_tab_bg": "#0A6B4F",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#2F5B48",
    "selection_text": "#FFFFFF",
    "scroll": "#375347",
    "chevron": "#DCEDE4",
    "chevron_muted": "#A6BCB0",
    "ok": "#5FD9A8",
    "bad": "#FF8A80",
    "warning_bg": "#463A15",
    "warning_fg": "#FFE2A0",
    "highlight_bg": "#2F5B48",
    "highlight_fg": "#FFFFFF",
    "danger_bg": "#FF8A80",
    "danger_fg": "#1A1110",
    "action_open": "#42C494",
    "action_edit": "#E0B654",
    "watermark_start": "#2f9a74",
    "watermark_mid": "#42C494",
    "watermark_end": "#E0B654",
    "icon_glyph": "#ffffff",
    "icons": dict(EMERALD_DARK_ICONS),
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

OCEAN_LIGHT = {
    "name": "light",
    "theme": "ocean",
    "bg": "#eaf2f6",
    "surface": "#ffffff",
    "surface_alt": "#f1f7fa",
    "text": "#16324a",
    "muted": "#567089",
    "border": "#bfd4e2",
    "border_soft": "#d9e6ef",
    "accent": "#1677c8",
    "accent_dark": "#0c4f8c",
    "accent_hover": "#1563a8",
    "accent_text": "#0c4f8c",
    "on_accent": "#ffffff",
    "button_bg": "#f4f9fc",
    "button_hover": "#e2f0f8",
    "button_pressed": "#cfe4f2",
    "disabled_bg": "#e6eef3",
    "input_bg": "#ffffff",
    "tab_bg": "#e2edf4",
    "tab_selected": "#ffffff",
    "selected_tab_bg": "#0c4f8c",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#c4e3f5",
    "selection_text": "#0d2f47",
    "scroll": "#b8d0df",
    "chevron": "#16324a",
    "chevron_muted": "#4f6d84",
    "ok": "#127a5c",
    "bad": "#b3261e",
    "warning_bg": "#f6e7b0",
    "warning_fg": "#5a4100",
    "highlight_bg": "#c4e3f5",
    "highlight_fg": "#0d2f47",
    "danger_bg": "#b3261e",
    "danger_fg": "#ffffff",
    "action_open": "#0c4f8c",
    "action_edit": "#8a5a10",
    "watermark_start": "#0c4f8c",
    "watermark_mid": "#1563a8",
    "watermark_end": "#2b7f8f",
    "icon_glyph": "#ffffff",
    "icons": dict(OCEAN_LIGHT_ICONS),
    "palette": {
        "categories": "#eef5f8",
        "categories_head": "#d3e4ee",
        "income": "#e8f5f3",
        "income_head": "#c3e3df",
        "expenses": "#f6efe7",
        "expenses_head": "#e8d8c5",
        "wages": "#f1f4e4",
        "wages_head": "#dde4be",
        "bas": "#e9eff8",
        "bas_head": "#c8d8ec",
        "reports": "#eaf4f4",
        "reports_head": "#c7e0e1",
    },
}

OCEAN_DARK = {
    "name": "dark",
    "theme": "ocean",
    "bg": "#0d1a24",
    "surface": "#142532",
    "surface_alt": "#1a2e3d",
    "text": "#e6f0f7",
    "muted": "#96b0c2",
    "border": "#2b4659",
    "border_soft": "#213848",
    "accent": "#4da8e8",
    "accent_dark": "#1b6ca8",
    "accent_hover": "#165a8c",
    "accent_text": "#4da8e8",
    "on_accent": "#ffffff",
    "button_bg": "#193040",
    "button_hover": "#234156",
    "button_pressed": "#102431",
    "disabled_bg": "#11212c",
    "input_bg": "#0a151d",
    "tab_bg": "#122430",
    "tab_selected": "#1b3242",
    "selected_tab_bg": "#1b6ca8",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#245a7d",
    "selection_text": "#ffffff",
    "scroll": "#31536a",
    "chevron": "#dcecf7",
    "chevron_muted": "#9fb8ca",
    "ok": "#5fd7b3",
    "bad": "#ff8a80",
    "warning_bg": "#483b17",
    "warning_fg": "#ffe3a0",
    "highlight_bg": "#245a7d",
    "highlight_fg": "#ffffff",
    "danger_bg": "#ff8a80",
    "danger_fg": "#141b22",
    "action_open": "#4da8e8",
    "action_edit": "#e6b450",
    "watermark_start": "#2f86c8",
    "watermark_mid": "#4da8e8",
    "watermark_end": "#63b8c9",
    "icon_glyph": "#ffffff",
    "icons": dict(OCEAN_DARK_ICONS),
    "palette": {
        "categories": "#1c2a34",
        "categories_head": "#283c49",
        "income": "#102f2c",
        "income_head": "#1a4641",
        "expenses": "#2a251f",
        "expenses_head": "#3b332a",
        "wages": "#252b1e",
        "wages_head": "#353d29",
        "bas": "#15263a",
        "bas_head": "#213a56",
        "reports": "#122b2e",
        "reports_head": "#1c4247",
    },
}

SUNSET_LIGHT = {
    "name": "light",
    "theme": "sunset",
    "bg": "#f7eee4",
    "surface": "#fffaf4",
    "surface_alt": "#fbf2e7",
    "text": "#3b2318",
    "muted": "#7a5a48",
    "border": "#e3c9b2",
    "border_soft": "#efdccb",
    "accent": "#b4532a",
    "accent_dark": "#7c3518",
    "accent_hover": "#9c4520",
    "accent_text": "#7c3518",
    "on_accent": "#ffffff",
    "button_bg": "#fdf5ec",
    "button_hover": "#f6e2d1",
    "button_pressed": "#edcfb6",
    "disabled_bg": "#f1e7dc",
    "input_bg": "#fffdf9",
    "tab_bg": "#f0e3d5",
    "tab_selected": "#fffaf4",
    "selected_tab_bg": "#7c3518",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#f2cfa4",
    "selection_text": "#3b2318",
    "scroll": "#dfc6ae",
    "chevron": "#3b2318",
    "chevron_muted": "#765845",
    "ok": "#4f6f2b",
    "bad": "#a82a1c",
    "warning_bg": "#f6dca0",
    "warning_fg": "#5a3b00",
    "highlight_bg": "#f2cfa4",
    "highlight_fg": "#3b2318",
    "danger_bg": "#a82a1c",
    "danger_fg": "#ffffff",
    "action_open": "#7c3518",
    "action_edit": "#8a5a10",
    "watermark_start": "#7c3518",
    "watermark_mid": "#9c4520",
    "watermark_end": "#9a6a1f",
    "icon_glyph": "#ffffff",
    "icons": dict(SUNSET_LIGHT_ICONS),
    "palette": {
        "categories": "#f7ead9",
        "categories_head": "#efd5b8",
        "income": "#eef1df",
        "income_head": "#d9dfb8",
        "expenses": "#f8e3d2",
        "expenses_head": "#edc4a7",
        "wages": "#f9efcf",
        "wages_head": "#eddca0",
        "bas": "#eee7e3",
        "bas_head": "#d9cbc2",
        "reports": "#f1ede0",
        "reports_head": "#ddd4bc",
    },
}

SUNSET_DARK = {
    "name": "dark",
    "theme": "sunset",
    "bg": "#1d1411",
    "surface": "#2a1d18",
    "surface_alt": "#33241d",
    "text": "#f4e7dc",
    "muted": "#c0a28d",
    "border": "#4d372b",
    "border_soft": "#3d2c23",
    "accent": "#e08a54",
    "accent_dark": "#9c5228",
    "accent_hover": "#7f421f",
    "accent_text": "#e08a54",
    "on_accent": "#ffffff",
    "button_bg": "#33241d",
    "button_hover": "#453026",
    "button_pressed": "#221713",
    "disabled_bg": "#251a15",
    "input_bg": "#17100d",
    "tab_bg": "#281c16",
    "tab_selected": "#3a2921",
    "selected_tab_bg": "#9c5228",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#7a4a31",
    "selection_text": "#ffffff",
    "scroll": "#5c4133",
    "chevron": "#f0dfd2",
    "chevron_muted": "#c4a894",
    "ok": "#a8cf72",
    "bad": "#ff8f7a",
    "warning_bg": "#4b3515",
    "warning_fg": "#ffe0a0",
    "highlight_bg": "#7a4a31",
    "highlight_fg": "#ffffff",
    "danger_bg": "#ff8f7a",
    "danger_fg": "#1d1411",
    "action_open": "#e08a54",
    "action_edit": "#f0c060",
    "watermark_start": "#b4582c",
    "watermark_mid": "#e08a54",
    "watermark_end": "#e0b654",
    "icon_glyph": "#ffffff",
    "icons": dict(SUNSET_DARK_ICONS),
    "palette": {
        "categories": "#30231a",
        "categories_head": "#423023",
        "income": "#24291a",
        "income_head": "#363e24",
        "expenses": "#33211a",
        "expenses_head": "#493124",
        "wages": "#302919",
        "wages_head": "#443b22",
        "bas": "#292324",
        "bas_head": "#3d3434",
        "reports": "#242620",
        "reports_head": "#383a30",
    },
}

VIOLET_LIGHT = {
    "name": "light",
    "theme": "violet",
    "bg": "#eeecf6",
    "surface": "#ffffff",
    "surface_alt": "#f5f3fb",
    "text": "#262238",
    "muted": "#686280",
    "border": "#d1cbe3",
    "border_soft": "#e4dff0",
    "accent": "#6b4bc4",
    "accent_dark": "#49318f",
    "gold": "#b88a1e",
    "accent_hover": "#5b3db0",
    "accent_text": "#49318f",
    "on_accent": "#ffffff",
    "button_bg": "#f7f5fc",
    "button_hover": "#ebe6f8",
    "button_pressed": "#ddd5f2",
    "disabled_bg": "#e9e6f1",
    "input_bg": "#fdfcff",
    "tab_bg": "#e7e2f2",
    "tab_selected": "#ffffff",
    "selected_tab_bg": "#49318f",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#d9cdf4",
    "selection_text": "#231b3f",
    "scroll": "#c9c0dd",
    "chevron": "#262238",
    "chevron_muted": "#625b79",
    "ok": "#276e4b",
    "bad": "#b3261e",
    "warning_bg": "#f4e3ae",
    "warning_fg": "#5a4000",
    "highlight_bg": "#d9cdf4",
    "highlight_fg": "#231b3f",
    "danger_bg": "#b3261e",
    "danger_fg": "#ffffff",
    "action_open": "#49318f",
    "action_edit": "#8a6410",
    "watermark_start": "#49318f",
    "watermark_mid": "#6b4bc4",
    "watermark_end": "#9a7318",
    "icon_glyph": "#ffffff",
    "icons": dict(VIOLET_LIGHT_ICONS),
    "palette": {
        "categories": "#f1eef8",
        "categories_head": "#dfd8ef",
        "income": "#e9f3ee",
        "income_head": "#cfe5d9",
        "expenses": "#f8ece6",
        "expenses_head": "#ecd3c3",
        "wages": "#f7f1df",
        "wages_head": "#eadfbf",
        "bas": "#ebedf8",
        "bas_head": "#d2d7ee",
        "reports": "#eef1f3",
        "reports_head": "#d5dde2",
    },
}

VIOLET_DARK = {
    "name": "dark",
    "theme": "violet",
    "bg": "#15131f",
    "surface": "#1f1c2d",
    "surface_alt": "#272336",
    "text": "#ece9f6",
    "muted": "#aaa3c0",
    "border": "#3b3552",
    "border_soft": "#2e2941",
    "accent": "#9d80eb",
    "accent_dark": "#5d44a8",
    "gold": "#e0b64c",
    "accent_hover": "#4d368f",
    "accent_text": "#9d80eb",
    "on_accent": "#ffffff",
    "button_bg": "#282438",
    "button_hover": "#35304a",
    "button_pressed": "#1a1726",
    "disabled_bg": "#1b1827",
    "input_bg": "#12101a",
    "tab_bg": "#1c1929",
    "tab_selected": "#2b263d",
    "selected_tab_bg": "#5d44a8",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#4b3f78",
    "selection_text": "#ffffff",
    "scroll": "#453e5d",
    "chevron": "#e6e1f5",
    "chevron_muted": "#b0a9c6",
    "ok": "#68d39b",
    "bad": "#ff8a80",
    "warning_bg": "#473a17",
    "warning_fg": "#ffe2a0",
    "highlight_bg": "#4b3f78",
    "highlight_fg": "#ffffff",
    "danger_bg": "#ff8a80",
    "danger_fg": "#15131f",
    "action_open": "#9d80eb",
    "action_edit": "#e0b64c",
    "watermark_start": "#7a5fd0",
    "watermark_mid": "#9d80eb",
    "watermark_end": "#e0b64c",
    "icon_glyph": "#ffffff",
    "icons": dict(VIOLET_DARK_ICONS),
    "palette": {
        "categories": "#262232",
        "categories_head": "#363044",
        "income": "#152c25",
        "income_head": "#224337",
        "expenses": "#2d211d",
        "expenses_head": "#402f28",
        "wages": "#2c281b",
        "wages_head": "#3d3724",
        "bas": "#1c2036",
        "bas_head": "#2b3252",
        "reports": "#182427",
        "reports_head": "#27383c",
    },
}

CONTRAST_LIGHT = {
    "name": "light",
    "theme": "contrast",
    "bg": "#ffffff",
    "surface": "#ffffff",
    "surface_alt": "#fffbe0",
    "text": "#000000",
    "muted": "#000000",
    "border": "#000000",
    "border_soft": "#000000",
    "accent": "#000000",
    "accent_dark": "#000000",
    "accent_hover": "#222222",
    "accent_text": "#000000",
    "on_accent": "#ffffff",
    "button_bg": "#ffffff",
    "button_hover": "#ffff00",
    "button_pressed": "#ffd800",
    "disabled_bg": "#e6e6e6",
    "input_bg": "#ffffff",
    "tab_bg": "#ffffff",
    "tab_selected": "#ffff00",
    "selected_tab_bg": "#000000",
    "selected_tab_fg": "#ffffff",
    "selection_bg": "#ffff00",
    "selection_text": "#000000",
    "scroll": "#000000",
    "chevron": "#000000",
    "chevron_muted": "#000000",
    "ok": "#006400",
    "bad": "#b00000",
    "warning_bg": "#ffff00",
    "warning_fg": "#000000",
    "highlight_bg": "#ffff00",
    "highlight_fg": "#000000",
    "danger_bg": "#b00000",
    "danger_fg": "#ffffff",
    "action_open": "#000000",
    "action_edit": "#000000",
    "watermark_start": "#000000",
    "watermark_mid": "#000000",
    "watermark_end": "#333333",
    "icon_glyph": "#ffffff",
    "icons": dict(CONTRAST_LIGHT_ICONS),
    "palette": {
        "categories": "#ffffff",
        "categories_head": "#ffff00",
        "income": "#ffffff",
        "income_head": "#fff7a8",
        "expenses": "#ffffff",
        "expenses_head": "#ffe9a8",
        "wages": "#ffffff",
        "wages_head": "#fff2a8",
        "bas": "#ffffff",
        "bas_head": "#ffffc0",
        "reports": "#ffffff",
        "reports_head": "#ffffc0",
    },
}

CONTRAST_DARK = {
    "name": "dark",
    "theme": "contrast",
    "bg": "#000000",
    "surface": "#000000",
    "surface_alt": "#141400",
    "text": "#ffffff",
    "muted": "#ffffff",
    "border": "#ffffff",
    "border_soft": "#ffffff",
    "accent": "#ffff00",
    "accent_dark": "#ffff00",
    "accent_hover": "#e6e600",
    "accent_text": "#ffff00",
    "on_accent": "#000000",
    "button_bg": "#000000",
    "button_hover": "#333300",
    "button_pressed": "#555500",
    "disabled_bg": "#222222",
    "input_bg": "#000000",
    "tab_bg": "#000000",
    "tab_selected": "#333300",
    "selected_tab_bg": "#ffff00",
    "selected_tab_fg": "#000000",
    "selection_bg": "#ffff00",
    "selection_text": "#000000",
    "scroll": "#ffffff",
    "chevron": "#ffffff",
    "chevron_muted": "#ffffff",
    "ok": "#00ff66",
    "bad": "#ff6666",
    "warning_bg": "#ffff00",
    "warning_fg": "#000000",
    "highlight_bg": "#ffff00",
    "highlight_fg": "#000000",
    "danger_bg": "#ff6666",
    "danger_fg": "#000000",
    "action_open": "#ffff00",
    "action_edit": "#ffff00",
    "watermark_start": "#ffffff",
    "watermark_mid": "#ffff00",
    "watermark_end": "#ffff00",
    "icon_glyph": "#000000",
    "icons": dict(CONTRAST_DARK_ICONS),
    "palette": {
        "categories": "#000000",
        "categories_head": "#333300",
        "income": "#000000",
        "income_head": "#232300",
        "expenses": "#000000",
        "expenses_head": "#2e2200",
        "wages": "#000000",
        "wages_head": "#2e2a00",
        "bas": "#000000",
        "bas_head": "#222233",
        "reports": "#000000",
        "reports_head": "#222233",
    },
}

LIGHT = CLASSIC_LIGHT
DARK = CLASSIC_DARK
THEMES = {"light": LIGHT, "dark": DARK}

COLOR_THEMES = {
    "classic": {"light": CLASSIC_LIGHT, "dark": CLASSIC_DARK},
    "emerald": {"light": EMERALD_LIGHT, "dark": EMERALD_DARK},
    "ocean": {"light": OCEAN_LIGHT, "dark": OCEAN_DARK},
    "sunset": {"light": SUNSET_LIGHT, "dark": SUNSET_DARK},
    "violet": {"light": VIOLET_LIGHT, "dark": VIOLET_DARK},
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
