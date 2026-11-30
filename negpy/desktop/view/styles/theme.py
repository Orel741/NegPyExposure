from dataclasses import dataclass, field
from typing import Dict


@dataclass(frozen=True)
class ThemeConfig:
    """
    Centralized UI styling constants.
    """

    # Fonts (families are resolved at runtime in styles/fonts.py). Four roles, in px:
    # small = caption/hint, base = body (also the QSS global), header = section, title = dialog.
    font_size_small: int = 12
    font_size_base: int = 13
    font_size_header: int = 14
    font_size_title: int = 16
    # The large Exposure figure over the Tone card's sliders.
    font_size_readout: int = 34
    # Chart axis and swatch captions only: the one size below the reading scale.
    font_size_micro: int = 9
    # A card's caption and a list row's second line, as in the window's mockup.
    font_size_caption: int = 11

    # Colors. Surfaces, darkest first. Panel and card surfaces are translucent (#AARRGGBB):
    # the main window paints a blurred copy of the open photo and soft glows behind them.
    # bg_dark is also the macOS window background (view/mac_window.py): an alternate theme updates that fix.
    bg_dark: str = "#0A0D16"
    bg_panel: str = "#8F111521"
    bg_input: str = "#0B0E17"
    bg_card: str = "#8F111521"
    bg_header: str = "#171C29"
    bg_selected: str = "#262B38"
    bg_hover: str = "#1E2331"
    bg_menu_selected: str = "#2A3142"
    # A checked toggle and a segmented control's current choice; also the Scan button's tint
    # while it cannot start or while it reads Stop.
    bg_checked: str = "#4F3122"
    bg_checked_hover: str = "#613922"
    border_checked: str = "#B35A1C"
    # The raised chip of the right panel's tab strip, a neutral step over its track.
    bg_segment: str = "#2A2F3C"
    # The main window's floating cards (styles/templates.glass_card) and their thin edge.
    glass_bg: str = "#8F111521"
    glass_edge: str = "#14FFFFFF"
    # A button resting on a card: a faint white lift over the glass.
    surface_button: str = "#0AFFFFFF"
    border_checked_hover: str = "#F07B24"
    # The primary action: the strongest button on a panel.
    bg_primary: str = "#F07B24"
    bg_primary_hover: str = "#FF9442"
    # Sync on the right bar: an orange tint over glass (#AARRGGBB).
    bar_accent_bg: str = "#33F07B24"
    # The open roll's row in the Library (#AARRGGBB).
    surface_button_open: str = "#14FFFFFF"
    bar_accent_edge: str = "#66F07B24"
    # The canvas pill (#AARRGGBB): a gray glass over the photo, and the thin divider between its groups.
    bar_pill_bg: str = "#B81C1D20"
    bar_divider: str = "#1AFFFFFF"
    # The Hot Folder card while it watches (#AARRGGBB): accent_blue at low alpha.
    hot_folder_bg: str = "#141EA7FF"
    hot_folder_edge: str = "#381EA7FF"
    # An edited card's frame-scope stripe and lit Frame icon; a roll-scope card takes border_checked_hover.
    border_scope_frame: str = "#5D4B24"
    # The dot on an edited control. A warning takes a sign in warn_amber, never a dot.
    mark_edited: str = "#F5A962"
    # The canvas strip's job bar: the one warm red bright enough to read as progress.
    progress_fill: str = "#E8690F"
    bg_accent_muted: str = "#2A2020"
    border_input: str = "#1D2230"
    border_primary: str = "#262B38"
    border_color: str = "#2D3342"
    border_hover: str = "#3A4152"
    # Keyboard focus: a neutral edge, as hover and the arrow-key row are neutral.
    border_focus: str = "#8A93A6"
    border_indicator: str = "#454C5E"
    slider_disabled: str = "#5A5D66"
    # The slider: a thin translucent track, an accent fill from the anchor, a white knob on a soft shadow.
    slider_track: str = "#1FFFFFFF"
    slider_fill: str = "#F07B24"
    slider_knob: str = "#FFFFFF"
    slider_shadow: str = "#66000000"
    # Temperature and Tint tracks: cool to warm, green to magenta.
    temp_cool: str = "#4C7BD9"
    temp_neutral: str = "#D9D3C4"
    temp_warm: str = "#E3A247"
    tint_green: str = "#4FB06A"
    tint_neutral: str = "#D2D2D2"
    tint_magenta: str = "#C25AB8"
    text_on_accent: str = "#FFFFFF"
    # The label and icon on the orange primary fill, where white reads too faint.
    text_on_primary: str = "#1C0D02"
    text_primary: str = "#F4F4F4"
    text_secondary: str = "#CACACA"
    # hint = readable secondary copy (5.1:1 on bg_panel); muted = disabled widgets only, and
    # too dim (3.0:1) for text a user must read.
    text_hint: str = "#9C9C9C"
    # A card's caption (Histogram, Library, Tone): a step quieter than a hint.
    text_caption: str = "#6E6F76"
    text_muted: str = "#707070"
    text_unit: str = "#8B8B8B"
    warn_amber: str = "#C79A3A"
    # Marks drawn over the photo: white on a dark edge or plate, which reads on any picture.
    mark_photo: str = "#FFFFFF"
    # The dark edge or plate under a photo mark; each site sets its own alpha (templates.with_alpha).
    mark_shadow: str = "#000000"
    # Errors and invalid input. Error copy takes the lighter tier, as the channel colors do: error
    # falls under 4.5:1 on a card, and a lighter error would dim the white mark on a failed-frame badge.
    error: str = "#D32F2F"
    error_text: str = "#FF6868"

    # Spacing scale (px)
    space_xs: int = 2
    space_sm: int = 4
    space_md: int = 6
    space_lg: int = 8
    space_xl: int = 12
    space_2xl: int = 16

    # Radius scale (px)
    radius_sm: int = 6
    radius_md: int = 8
    radius_lg: int = 12

    # Surface overlay tokens (rgba). Integer alpha where a widget sheet reads it.
    surface_scrim: str = "rgba(5, 5, 5, 115)"
    surface_pill: str = "rgba(0, 0, 0, 140)"
    surface_reveal_flash: str = "rgba(240, 123, 36, 0.30)"  # border_checked_hover, faint
    surface_hover_faint: str = "#0CFFFFFF"  # #AARRGGBB: QColor reads it, not rgba()
    surface_overlay: str = "rgba(17,21,33,0.88)"
    # A card header over its chart: light enough for the chart to read through.
    header_veil: str = "rgba(17,21,33,0.55)"
    header_veil_hover: str = "rgba(30,36,52,0.62)"
    surface_overlay_hover: str = "rgba(30,36,52,0.88)"

    # Font weight scale
    weight_regular: int = 400
    weight_medium: int = 500
    weight_semibold: int = 600
    weight_bold: int = 700

    # Channel colors: fills (histogram, chart bands) and a lighter tier for text, dots and
    # slider handles, where the fill tier falls under 4.5:1 on the panel.
    channel_red: str = "#D32F2F"
    channel_green: str = "#388E3C"
    channel_blue: str = "#1976D2"
    channel_red_text: str = "#FF6868"
    channel_green_text: str = "#5ADC78"
    channel_blue_text: str = "#6398FF"
    # Subtractive filtration sliders.
    filter_cyan: str = "#00B1B1"
    filter_magenta: str = "#B100B1"
    filter_yellow: str = "#B1B100"
    # Dodge & Burn: the same amber and blue on the overlay, the mask list and the printing notes.
    dodge: str = "#E8C84A"
    burn: str = "#4A8FE8"
    # Contrast Mask band on the Analysis chart.
    chart_mask: str = "#AF8CFF"
    # Film-mode chips: orange mask, silver grey, slide blue.
    mode_c41: str = "#E08A3C"
    mode_bw: str = "#8C8C8C"
    mode_e6: str = "#4FB0D8"

    # Canvas background swatches, equal CIE L* steps from black to white.
    canvas_bg_black: str = "#070707"
    canvas_bg_dark_grey: str = "#0E121C"
    canvas_bg_mid_grey: str = "#6F6F6F"
    canvas_bg_light_grey: str = "#AAAAAA"
    canvas_bg_white: str = "#E8E8E8"

    # The secondary accent: the info chip and the window's blue glow.
    accent_blue: str = "#1EA7FF"
    # The window's ambient glows behind the glass panels (MainWindow.paintEvent).
    glow_warm: str = "#33F07B24"
    glow_violet: str = "#337C52E6"
    glow_blue: str = "#291E8CFF"
    # The veil over the blurred photo behind the panels.
    bleed_veil: str = "#B30A0D16"

    # Status semantic
    status_success: str = "#3DDC84"

    sidebar_expanded_defaults: Dict[str, bool] = field(
        default_factory=lambda: {
            "analysis": True,
            "baseline": True,
            "process": False,
            "color": True,
            "tone": True,
            "paper": True,
            "geometry": True,
            "autocrop": True,
            "optics": False,
            "assembly": False,
            "lab": True,
            "retouch": True,
        }
    )


THEME = ThemeConfig()
# Scene marks cycle through existing tokens; red is left out because it reads as an error or the selection mat.
SCENE_COLORS = (THEME.channel_blue, THEME.status_success, THEME.warn_amber, THEME.filter_magenta, THEME.filter_cyan, THEME.mode_c41)


def scene_color(ordinal: int) -> str:
    return SCENE_COLORS[(ordinal - 1) % len(SCENE_COLORS)]
