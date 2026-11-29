import numpy as np
import pytest

from negpy.features.exposure.normalization import LogNegativeBounds, resolve_bounds_detailed
from negpy.features.process.models import ProcessConfig

_AUTO = LogNegativeBounds((-2.0, -2.1, -2.2), (-0.3, -0.4, -0.5))
_DMIN = (-0.1, -0.2, -0.4)
_DMAX = (-1.8, -1.9, -2.4)


def _t(b: LogNegativeBounds) -> tuple:
    return tuple(b.floors), tuple(b.ceils)


def _resolve(**kw) -> tuple:
    final, base = resolve_bounds_detailed(ProcessConfig(**kw), lambda: _AUTO)
    return _t(final), _t(base)


@pytest.mark.parametrize(
    ("picks", "expected"),
    [
        ({}, (_AUTO.floors, _AUTO.ceils)),
        ({"manual_dmin": _DMIN}, (_AUTO.floors, _DMIN)),
        ({"manual_dmax": list(_DMAX)}, (_DMAX, _AUTO.ceils)),
        ({"manual_dmin": _DMIN, "manual_dmax": _DMAX}, (_DMAX, _DMIN)),
    ],
)
def test_a_picked_end_replaces_that_end_of_the_analysis(picks, expected):
    final, base = _resolve(**picks)
    assert final == expected
    assert base == (expected[0], _AUTO.ceils)


def test_a_dmin_denser_than_the_frame_keeps_its_balance_and_moves_to_the_frames_thin_end():
    from negpy.domain.types import LUMA_B, LUMA_G, LUMA_R

    dense = (-0.33, -0.45, -0.52)
    final, base = _resolve(manual_dmin=dense)
    luma = lambda c: LUMA_R * c[0] + LUMA_G * c[1] + LUMA_B * c[2]  # noqa: E731
    assert base == _t(_AUTO)
    assert luma(final[1]) == pytest.approx(luma(_AUTO.ceils))
    assert np.diff(np.subtract(final[1], dense)) == pytest.approx([0.0, 0.0])


_LOCKED = LogNegativeBounds((-1.5, -1.5, -1.5), (-0.2, -0.2, -0.2))
_ON_ROLL_AVERAGE = dict(use_luma_average=True, use_color_average=True, locked_floors=_LOCKED.floors, locked_ceils=_LOCKED.ceils)


def test_a_picked_dmin_wins_over_the_roll_average_and_dmax_does_not():
    final, base = _resolve(manual_dmin=_DMIN, manual_dmax=_DMAX, **_ON_ROLL_AVERAGE)
    assert final == (_LOCKED.floors, _DMIN)
    assert base == _t(_LOCKED)


@pytest.mark.parametrize("averages", [{}, _ON_ROLL_AVERAGE, dict(_ON_ROLL_AVERAGE, use_luma_average=False)])
def test_the_roll_dmin_sets_the_thin_end_and_stays_out_of_the_persisted_base(averages):
    from negpy.features.exposure.normalization import luma_source_bounds

    process = ProcessConfig(roll_dmin=_DMIN, **averages)
    final, base = resolve_bounds_detailed(process, lambda: _AUTO)
    assert tuple(final.ceils) == _DMIN
    assert tuple(base.ceils) != _DMIN
    assert tuple(luma_source_bounds(process, base).ceils) == _DMIN


def test_the_frames_own_dmin_wins_over_the_rolls():
    own = (-0.15, -0.25, -0.55)
    final, _ = _resolve(manual_dmin=own, roll_dmin=_DMIN)
    assert final[1] == own


def _controller():
    from dataclasses import replace
    from unittest.mock import MagicMock

    from negpy.desktop.controller import AppController
    from negpy.desktop.session import AppState

    ctrl = AppController.__new__(AppController)
    ctrl.state = AppState()
    ctrl.state.config = replace(ctrl.state.config, process=replace(ctrl.state.config.process, local_floors=(-1.0,) * 3, lock_bounds=True))
    ctrl.state.last_metrics = {"final_bounds": LogNegativeBounds((-1.0, -1.0, -1.0), (0.0, 0.0, 0.0))}
    ctrl.set_status = MagicMock()
    ctrl.set_active_tool = MagicMock()
    ctrl.tool_sync_requested = MagicMock()
    ctrl.apply_config = lambda config, **_k: setattr(ctrl.state, "config", config)
    return ctrl


def _click(ctrl, field, value):
    from unittest.mock import MagicMock

    ctrl._sample_normalized_patch = MagicMock(return_value=[value] * 8 + [(1.0, 1.0, 1.0)])
    ctrl._handle_bounds_pick(0.5, 0.5, field)


def test_each_tool_sets_its_own_end_and_disarms():
    from negpy.desktop.session import ToolMode

    ctrl = _controller()
    _click(ctrl, "manual_dmax", (0.1, 0.2, 0.3))
    proc = ctrl.state.config.process
    assert proc.manual_dmax == pytest.approx((-0.9, -0.8, -0.7)) and proc.manual_dmin is None
    assert proc.local_floors == (0.0, 0.0, 0.0)  # measured again even under Lock Bounds
    ctrl.set_active_tool.assert_called_once_with(ToolMode.NONE)

    _click(ctrl, "manual_dmin", (0.9, 0.8, 0.7))
    assert ctrl.state.config.process.manual_dmin == pytest.approx((-0.1, -0.2, -0.3))
    assert ctrl.state.config.process.manual_dmin_at == (0.5, 0.5)


def test_a_pick_in_an_open_roll_sets_the_rolls_dmin_and_shift_sets_the_frames(monkeypatch):
    from unittest.mock import MagicMock

    from PyQt6.QtCore import Qt

    from negpy.desktop import controller as controller_module

    ctrl = _controller()
    ctrl.state.active_roll_id = "roll-1"
    ctrl.state.uploaded_files = [{"hash": "a"}, {"hash": "b"}]
    ctrl.state.current_file_hash = "a"
    ctrl.refresh_thumbnails_for = MagicMock()
    ctrl.session = MagicMock()
    stored = {}
    monkeypatch.setattr(controller_module.rolls, "set_roll_dmin", lambda _repo, _rid, v: stored.update(dmin=v) or True)
    monkeypatch.setattr(controller_module.rolls, "roll_dmin", lambda _repo, _rid: stored.get("dmin"))
    modifiers = MagicMock(return_value=Qt.KeyboardModifier.NoModifier)
    monkeypatch.setattr(controller_module.QApplication, "keyboardModifiers", modifiers)

    _click(ctrl, "manual_dmin", (0.9, 0.8, 0.7))
    proc = ctrl.state.config.process
    assert stored["dmin"] == pytest.approx((-0.1, -0.2, -0.3))
    assert proc.roll_dmin == stored["dmin"] and proc.manual_dmin is None
    ctrl.refresh_thumbnails_for.assert_called_once_with(["b"])

    modifiers.return_value = Qt.KeyboardModifier.ShiftModifier
    _click(ctrl, "manual_dmin", (0.5, 0.5, 0.5))
    assert ctrl.state.config.process.manual_dmin == pytest.approx((-0.5, -0.5, -0.5))
    assert stored["dmin"] == pytest.approx((-0.1, -0.2, -0.3))

    ctrl.clear_bounds_pick("manual_dmin")
    assert ctrl.state.config.process.manual_dmin is None and stored["dmin"] is not None
    ctrl.clear_bounds_pick("manual_dmin")
    assert stored["dmin"] is None and ctrl.state.config.process.roll_dmin is None


def test_a_pick_with_metering_set_to_frame_sets_only_the_frames_dmin(monkeypatch):
    from unittest.mock import MagicMock

    from PyQt6.QtCore import Qt

    from negpy.desktop import controller as controller_module

    ctrl = _controller()
    ctrl.state.active_roll_id = "roll-1"
    ctrl.state.current_file_hash = "a"
    ctrl.session = MagicMock()
    ctrl.refresh_thumbnails_for = MagicMock()
    set_roll_dmin = MagicMock(return_value=True)
    monkeypatch.setattr(controller_module.rolls, "set_roll_dmin", set_roll_dmin)
    monkeypatch.setattr(controller_module.rolls, "frame_override_cards", lambda _repo, _rid, _hash: {"process"})
    monkeypatch.setattr(controller_module.QApplication, "keyboardModifiers", MagicMock(return_value=Qt.KeyboardModifier.NoModifier))

    _click(ctrl, "manual_dmin", (0.9, 0.8, 0.7))
    assert ctrl.state.config.process.manual_dmin == pytest.approx((-0.1, -0.2, -0.3))
    set_roll_dmin.assert_not_called()
    ctrl.refresh_thumbnails_for.assert_not_called()


def test_clear_forgets_only_its_own_end():
    ctrl = _controller()
    _click(ctrl, "manual_dmin", (0.9, 0.8, 0.7))
    _click(ctrl, "manual_dmax", (0.1, 0.2, 0.3))
    ctrl.clear_bounds_pick("manual_dmin")
    proc = ctrl.state.config.process
    assert proc.manual_dmin is None and proc.manual_dmin_at is None
    assert proc.manual_dmax is not None and proc.manual_dmax_at is not None
    assert ctrl.has_bounds_picks()


def test_the_tools_are_registered():
    from negpy.desktop.session import UNCROPPED_PREVIEW_TOOLS, ToolMode
    from negpy.desktop.view.canvas.toolbar import _CANVAS_TOOLS
    from negpy.desktop.view.shortcut_registry import REGISTRY

    for action, mode in (("dmin_pick", ToolMode.DMIN_PICK), ("dmax_pick", ToolMode.DMAX_PICK)):
        assert action in REGISTRY
        assert mode in UNCROPPED_PREVIEW_TOOLS
        assert any(not isinstance(spec, str) and spec[0] is mode for spec in _CANVAS_TOOLS)


def test_both_engines_render_with_the_picked_bounds():
    from dataclasses import replace

    from negpy.domain.interfaces import PipelineContext
    from negpy.domain.models import WorkspaceConfig
    from negpy.features.process.models import ProcessMode
    from negpy.infrastructure.gpu.device import GPUDevice
    from negpy.infrastructure.simulated.images import film

    if not GPUDevice.get().is_available:
        pytest.skip("GPU not available")
    from negpy.services.rendering.engine import DarkroomEngine
    from negpy.services.rendering.gpu_engine import GPUEngine

    img = np.ascontiguousarray(film(600, 900, 3, 24)[0], dtype=np.float32)
    cfg = WorkspaceConfig()
    cfg = replace(cfg, process=replace(cfg.process, manual_dmin=(-0.2, -0.3, -0.5), manual_dmax=(-1.6, -1.7, -2.0)))
    engine = GPUEngine()
    try:
        _tex, gpu = engine.process_to_texture(
            img, cfg, scale_factor=1.0, apply_layout=False, readback_metrics=True, source_hash="pick", analysis_source_hash="pick"
        )
    finally:
        engine.destroy_all()
    context = PipelineContext(scale_factor=1.0, original_size=(900, 600), process_mode=ProcessMode.C41)
    DarkroomEngine().process(img, cfg, "pick", context=context)

    for engine_bounds in (gpu["log_bounds_base"], context.metrics["log_bounds_base"]):
        assert _t(engine_bounds)[0] == pytest.approx((-1.6, -1.7, -2.0))
    final = resolve_bounds_detailed(cfg.process, lambda: context.metrics["log_bounds_base"])[0]
    lift = final.ceils[1] - (-0.3)
    assert lift >= 0.0 and final.ceils == pytest.approx((-0.2 + lift, -0.3 + lift, -0.5 + lift))
    for engine_bounds in (gpu["log_bounds"], context.metrics["final_bounds"]):
        assert np.ravel(_t(engine_bounds)) == pytest.approx(np.ravel(_t(final)), abs=1e-4)


def test_the_readout_colors_each_channel():
    from negpy.desktop.view.sidebar.process import _picked_densities
    from negpy.desktop.view.styles.theme import THEME

    text = _picked_densities((-0.21, -0.48, -0.83))
    for color, part in ((THEME.channel_red_text, "R 0.21"), (THEME.channel_green_text, "G 0.48"), (THEME.channel_blue_text, "B 0.83")):
        assert f'<span style="color:{color}">{part}</span>' in text
    assert _picked_densities(None) == "Auto"


def test_a_pick_location_never_reaches_the_thumbnail():
    from dataclasses import replace

    from negpy.domain.models import WorkspaceConfig
    from negpy.services.assets.thumbnail_fingerprint import thumbnail_fingerprint

    cfg = WorkspaceConfig()
    moved = replace(cfg, process=replace(cfg.process, manual_dmin_at=(0.1, 0.2)))

    def fp(c):
        return thumbnail_fingerprint(c, workspace_color_space="Adobe RGB", input_icc_path=None)

    assert fp(cfg) == fp(moved)


@pytest.mark.parametrize("answer", ["roll", "frame", None])
def test_a_pick_in_an_open_roll_asks_for_its_scope(monkeypatch, answer):
    from unittest.mock import MagicMock

    from PyQt6.QtCore import Qt

    from negpy.desktop import controller as controller_module

    ctrl = _controller()
    ctrl.state.active_roll_id = "roll-1"
    ctrl.state.uploaded_files = [{"hash": "a"}]
    ctrl.state.current_file_hash = "a"
    ctrl.refresh_thumbnails_for = MagicMock()
    ctrl.session = MagicMock()
    ctrl.dmin_scope_prompt = MagicMock(return_value=answer)
    set_roll_dmin = MagicMock(return_value=True)
    monkeypatch.setattr(controller_module.rolls, "set_roll_dmin", set_roll_dmin)
    monkeypatch.setattr(controller_module.rolls, "frame_override_cards", lambda _repo, _rid, _hash: set())
    monkeypatch.setattr(controller_module.QApplication, "keyboardModifiers", MagicMock(return_value=Qt.KeyboardModifier.NoModifier))

    _click(ctrl, "manual_dmin", (0.9, 0.8, 0.7))
    proc = ctrl.state.config.process
    ctrl.dmin_scope_prompt.assert_called_once()
    assert set_roll_dmin.called == (answer == "roll")
    assert (proc.manual_dmin is not None) == (answer == "frame")


def test_a_shift_click_does_not_ask(monkeypatch):
    from unittest.mock import MagicMock

    from PyQt6.QtCore import Qt

    from negpy.desktop import controller as controller_module

    ctrl = _controller()
    ctrl.state.active_roll_id = "roll-1"
    ctrl.state.current_file_hash = "a"
    ctrl.session = MagicMock()
    ctrl.dmin_scope_prompt = MagicMock(return_value="roll")
    monkeypatch.setattr(controller_module.rolls, "frame_override_cards", lambda _repo, _rid, _hash: set())
    monkeypatch.setattr(controller_module.QApplication, "keyboardModifiers", MagicMock(return_value=Qt.KeyboardModifier.ShiftModifier))

    _click(ctrl, "manual_dmin", (0.9, 0.8, 0.7))
    ctrl.dmin_scope_prompt.assert_not_called()
    assert ctrl.state.config.process.manual_dmin is not None
