"""Signal wiring of the right panel's analysis refresh, and its tab switch.

_paint_negative_peek emits image_updated only, never metrics_available, so the
image_updated path must refresh the histograms itself or entering Peek Negative
leaves the chart in print mode.

Stubs on the unbound methods throughout: no test in this repo constructs a real
RightPanel, since it pulls in a full chain of sidebars that need a real controller.
"""

from typing import Optional
from unittest.mock import MagicMock

from negpy.desktop.session import AppState
from negpy.desktop.view.sidebar.right_panel import RightPanel


def _panel_stub(last_metrics: dict, peek_frame: Optional[dict] = None) -> MagicMock:
    panel = MagicMock()
    state = AppState(last_metrics=last_metrics, negative_peek=peek_frame is not None, peek_frame=peek_frame)
    panel.controller.state = panel.controller.session.state = state
    panel._clip_fracs = (None, None)
    # Nothing is being soft-proofed in these stubs, so the printability row is absent.
    panel._gamut_fraction.return_value = None
    return panel


def test_update_analysis_refreshes_histograms() -> None:
    metrics = {"interactive": False, "histogram_density": [1.0]}
    panel = _panel_stub(metrics, peek_frame={"interactive": False})

    RightPanel._update_analysis(panel)

    panel._update_histograms.assert_called_once_with(metrics)


def test_update_analysis_tracks_mid_gesture_frames() -> None:
    metrics = {"interactive": True, "histogram_density": [1.0]}
    panel = _panel_stub(metrics)

    RightPanel._update_analysis(panel)

    panel._update_histograms.assert_called_once_with(metrics)


def test_a_peek_refreshes_over_a_stale_interactive_print() -> None:
    """Flat Peek renders with readback_metrics=False, so the print can still say interactive."""
    metrics = {"interactive": True, "histogram_density": [1.0]}
    panel = _panel_stub(metrics, peek_frame={"interactive": False})

    RightPanel._update_analysis(panel)

    panel._update_histograms.assert_called_once_with(metrics)


def _tab_panel_stub() -> MagicMock:
    panel = MagicMock()
    panel._tab_keys = ["adjust", "crop", "retouch", "history"]
    return panel


def test_show_tab_by_key_dispatches_to_a_tab():
    panel = _tab_panel_stub()

    RightPanel.show_tab_by_key(panel, "crop")

    panel._switch_tab.assert_called_once_with(1)


def test_show_tab_by_key_opens_the_export_window():
    panel = _tab_panel_stub()

    RightPanel.show_tab_by_key(panel, "export")

    panel.open_export_dialog.assert_called_once_with()
    panel._switch_tab.assert_not_called()


def test_show_tab_by_key_ignores_an_unknown_key():
    panel = _tab_panel_stub()

    RightPanel.show_tab_by_key(panel, "not-a-real-tab")

    panel._switch_tab.assert_not_called()


def test_reveal_section_switches_to_the_section_tab():
    panel = _tab_panel_stub()
    panel._section_tab_index = {"retouch_section": 2}

    RightPanel.reveal_section(panel, "retouch_section")

    panel._switch_tab.assert_called_once_with(2)


def test_reveal_section_ignores_a_section_on_no_tab():
    panel = _tab_panel_stub()
    panel._section_tab_index = {}

    RightPanel.reveal_section(panel, "sensor_section")

    panel._switch_tab.assert_not_called()


def test_the_canvas_never_shows_the_analysis_overlay():
    assert RightPanel.analysis_overlay_wanted(MagicMock()) is False


def test_scroll_to_centered_moves_a_row_already_in_view(qapp):
    from PyQt6.QtWidgets import QApplication, QLabel, QScrollArea, QVBoxLayout, QWidget

    area = QScrollArea()
    area.setWidgetResizable(True)
    body = QWidget()
    layout = QVBoxLayout(body)
    rows = [QLabel(f"row {i}") for i in range(60)]
    for row in rows:
        row.setFixedHeight(20)
        layout.addWidget(row)
    area.setWidget(body)
    area.resize(200, 300)
    area.show()
    QApplication.processEvents()
    target = rows[12]

    RightPanel.scroll_to(MagicMock(), target, centered=True)

    y = target.mapTo(area.viewport(), target.rect().topLeft()).y()
    assert abs(y - area.viewport().height() // 3) <= 1


def test_update_analysis_tells_the_strip_whether_placement_is_available() -> None:
    panel = _panel_stub({"interactive": False, "histogram_density": [1.0]})
    panel.controller.zone_placement_available.return_value = False

    RightPanel._update_analysis(panel)

    panel.zone_strip.set_placement_enabled.assert_called_once_with(False)


def test_histogram_scale_choice_sets_the_chart_and_persists() -> None:
    panel = MagicMock()

    RightPanel._on_histogram_scale(panel, True)

    panel.curve_widget.set_log_scale.assert_called_once_with(True)
    panel.controller.session.repo.save_global_setting.assert_called_once_with("histogram_log_scale", True)


def test_chart_colors_follow_color_vision() -> None:
    from negpy.desktop.view.styles.color_vision import palette_for

    panel = MagicMock()
    panel.controller.state = AppState(color_vision="tritan")

    RightPanel._sync_chart_colors(panel)

    panel.curve_widget.set_zone_colors.assert_called_once_with(*palette_for("tritan").dodge_burn)
    panel.waveform_widget.set_clip_colors.assert_called_once_with(*palette_for("tritan").pair)
    panel.parade_widget.set_clip_colors.assert_called_once_with(*palette_for("tritan").pair)
    panel.zone_strip.set_clip_colors.assert_called_once_with(*palette_for("tritan").pair)
    panel.clipping_btn.setIcon.assert_called_once()


def test_the_tone_card_histogram_follows_color_vision() -> None:
    from negpy.desktop.view.sidebar.controls_panel import ControlsPanel
    from negpy.desktop.view.styles.color_vision import palette_for

    panel = MagicMock()
    panel.controller.state = AppState(color_vision="tritan")

    ControlsPanel._sync_clip_colors(panel)

    panel.tone_histogram.set_clip_colors.assert_called_once_with(*palette_for("tritan").pair)


def test_roll_tab_apply_gives_the_roll_every_card_of_the_visible_sections():
    """The Roll tab bar's Apply pushes, like each card's Roll button; a hidden card stays out."""
    from negpy.desktop.view.sidebar.controls_panel import ControlsPanel

    shown, hidden = MagicMock(), MagicMock()
    shown.isHidden.return_value = False
    hidden.isHidden.return_value = True
    panel = MagicMock()
    panel._roll_sections.return_value = (("film", shown), ("optics", shown), ("demosaic", hidden))

    ControlsPanel.push_roll_cards(panel)

    panel.controller.set_card_scope.assert_called_once_with(("film", "lens", "flatfield"), "roll")
