from __future__ import annotations

from negpy.kernel.system.i18n import tr

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QApplication

from negpy.desktop.view.shortcut_registry import display_key, key_for
from negpy.desktop.view.widgets.tutorial_overlay import Offer, TutorialStep

if TYPE_CHECKING:
    from negpy.desktop.view.main_window import MainWindow

BASICS = tr("Basics")
FRAMING = tr("Framing")
PRINTING = tr("Printing")
LOOK = tr("Look & Finish")
SEEING = tr("Seeing the Print")
OUTPUT = tr("Output & Records")


def _k(action_id: str) -> str:
    """The action's current key, bold, so a rebind never leaves the tour teaching a dead key."""
    return f"<b>{display_key(key_for(action_id))}</b>"


def _load_demo(w: "MainWindow") -> None:
    from negpy.desktop.view.widgets.tutorial_demo import write_demo
    from negpy.kernel.system.config import BASE_USER_DIR

    w.controller.request_asset_discovery([str(write_demo(Path(BASE_USER_DIR) / "tour"))], auto_open=True)


_DEMO = Offer(tr("Load Demo Negative"), _load_demo, lambda w: not w.state.current_file_path)


def _marked(w: "MainWindow", mark: str) -> bool:
    files, i = w.state.uploaded_files, w.state.selected_file_idx
    return 0 <= i < len(files) and bool(files[i].get(mark))


def _palette_open(_w: "MainWindow") -> bool:
    from negpy.desktop.view.widgets.command_palette import CommandPalette

    return isinstance(QApplication.activePopupWidget(), CommandPalette)


def _put_down(w: "MainWindow") -> None:
    from negpy.desktop.session import ToolMode

    st = w.state
    esc = w.shortcut_manager.action_for("cancel_tool")
    for _ in range(12):
        busy = (
            st.active_tool != ToolMode.NONE,
            st.test_strip or st.test_strip_pending,
            st.negative_peek or st.embedded_peek or st.flat_peek or st.flatfield_peek or st.average_peek,
            st.compare_mode,
            st.grain_focuser,
            st.zone_arm_target is not None,
            w.light_table_active(),
        )
        if esc is None or not any(busy):
            return
        esc()


def _resume_offer() -> Offer:
    def saved(w: "MainWindow") -> int:
        value = w.controller.session.repo.get_global_setting("tutorial_resume", 0)
        return value if isinstance(value, int) else 0

    return Offer(
        tr("Resume Where You Left Off"),
        lambda w: w.tutorial_overlay.goto(saved(w)),
        lambda w: w.tutorial_overlay.index == 0 and saved(w) > 0,
    )


def build(window: "MainWindow") -> list[TutorialStep]:
    """Return the ordered list of tutorial steps for *window*."""

    def canvas(w: "MainWindow"):
        return w.canvas_slot

    def cp(w: "MainWindow"):
        return w.controls_panel

    def rp(w: "MainWindow"):
        return w.right_panel

    def fb(w: "MainWindow"):
        return w.file_browser

    step = partial(TutorialStep, also=canvas, post_hook=_put_down)

    return [
        step(
            BASICS,
            tr("Welcome to NegPy"),
            tr(
                "NegPy turns scans of color negatives into finished pictures. Load a roll, sample the film border, "
                "crop, adjust and export.<br><br>"
                "The chapter menu jumps anywhere. A circle marks a task to try; Undo reverses it."
            ),
            lambda w: None,
            offer=_resume_offer(),
        ),
        step(
            BASICS,
            tr("The Screen"),
            tr(
                "The Library is on the left, the picture in the middle and the <b>Film Strip</b> under it. "
                "The tabs on the right adjust the open frame. Edits save by themselves."
            ),
            lambda w: rp(w).switcher,
        ),
        step(
            BASICS,
            tr("Find Anything"),
            tr("Every slider, card and action is one search away. Type what you want in your own words, and NegPy opens the control."),
            lambda w: w.drawer.titleBarWidget(),
            task=tr("Press {value} and type a word such as “grade”.", value=_k("command_palette")),
            watch=_palette_open,
        ),
        step(
            BASICS,
            tr("The Library: Rolls"),
            tr(
                "A <b>roll</b> is a group of frames, usually one film. <b>+</b> imports a folder as a roll. "
                "NegPy never moves or changes your files."
            ),
            lambda w: rp(w).library_tree.tree,
            task=tr("Open a frame: double-click a roll, or load the demo negative."),
            watch=lambda w: w.state.current_file_path,
            guide=("library", "Library"),
            offer=_DEMO,
        ),
        step(
            BASICS,
            tr("Keep and Reject"),
            tr(
                "Mark the frames you want. {value} keeps a frame and {value1} rejects it; batch exports skip rejects. "
                "The filter box finds frames by name or by details such as <code>film:portra</code>.",
                value=_k("toggle_keep"),
                value1=_k("toggle_reject"),
            ),
            lambda w: fb(w).list_view,
            task=tr("Press {value} to keep this frame.", value=_k("toggle_keep")),
            watch=lambda w: _marked(w, "keeper"),
            guide=("frames", "Film Strip"),
            offer=_DEMO,
        ),
        step(
            BASICS,
            tr("Sample the Film Border"),
            tr(
                "Click <b>Sample Film Border</b>, then the clear film between two frames. NegPy asks if the border "
                "is for the whole roll or only this frame."
            ),
            lambda w: cp(w).film_base_section,
            focus=lambda w: cp(w).process_sidebar.dmin_btn,
            pre_hook=lambda w: rp(w).show_tab_by_key("adjust"),
            task=tr("Click Sample Film Border, then the film border on the picture."),
            watch=lambda w: w.state.config.process.manual_dmin,
            guide=("film_base", "Film Base"),
            offer=_DEMO,
        ),
        step(
            FRAMING,
            tr("Crop"),
            tr(
                "<b>Draw</b>: drag a corner to resize the crop, the inside to move it, or outside the box to rotate. "
                "<b>Auto Crop</b> finds the edges by itself. {value} changes the composition guide.",
                value=_k("crop_guide_next"),
            ),
            lambda w: cp(w).autocrop_section,
            pre_hook=lambda w: rp(w).show_tab_by_key("crop"),
            focus=lambda w: cp(w).autocrop_sidebar.manual_crop_btn,
            task=tr("Click Draw and drag a new rectangle on the picture. Enter confirms."),
            watch=lambda w: w.state.config.geometry.crop_rect,
            guide=("autocrop", "Crop"),
            offer=_DEMO,
        ),
        step(
            FRAMING,
            tr("Straighten"),
            tr(
                "<b>Level</b>: draw a line along the horizon, and the picture turns to level it. <b>Fine Rotation</b> turns it in small steps."
            ),
            lambda w: cp(w).geometry_section,
            focus=lambda w: cp(w).geometry_sidebar.straighten_btn,
            guide=("geometry", "Straighten"),
        ),
        step(
            PRINTING,
            tr("Exposure"),
            tr(
                "<b>Exposure</b> sets how light or dark the picture is. Higher is lighter. "
                "Auto Density sets the brightness of each frame; your change adjusts from there."
            ),
            lambda w: cp(w).tone_section,
            pre_hook=lambda w: rp(w).show_tab_by_key("adjust"),
            focus=lambda w: cp(w).tone_sidebar.exposure_slider,
            task=tr("Drag Exposure and watch the picture."),
            watch=lambda w: w.state.config.exposure.density,
            guide=("tone", "Tone"),
            offer=_DEMO,
        ),
        step(
            PRINTING,
            tr("Contrast"),
            tr(
                "<b>Contrast</b> sets the difference between dark and light tones. Higher gives more contrast. "
                "Auto Grade sets the contrast of each frame; your change adjusts from there."
            ),
            lambda w: cp(w).tone_section,
            focus=lambda w: cp(w).tone_sidebar.grade_slider,
            task=tr("Drag Contrast."),
            watch=lambda w: w.state.config.exposure.grade,
            guide=("tone", "Tone"),
            offer=_DEMO,
        ),
        step(
            PRINTING,
            tr("Lights and Darks"),
            tr(
                "<b>Lights</b> and <b>Darks</b> change only the highlights or only the shadows. "
                "<b>Whites</b> and <b>Blacks</b> move the two ends of the tone range."
            ),
            lambda w: cp(w).tone_section,
            focus=lambda w: cp(w).tone_sidebar.shadow_density_slider,
            task=tr("Drag Lights, Darks, Whites or Blacks."),
            watch=lambda w: tuple(getattr(w.state.config.exposure, f) for f in ("shadow_density", "highlight_density", "whites", "blacks")),
            guide=("tone", "Tone"),
            offer=_DEMO,
        ),
        step(
            PRINTING,
            tr("Color"),
            tr(
                "<b>Temperature</b> makes the picture warmer or cooler, and <b>Tint</b> greener or more magenta. "
                "The dropper makes a gray area you click neutral."
            ),
            lambda w: cp(w).color_section,
            task=tr("Drag Temperature or Tint, or click the dropper and then a gray area."),
            watch=lambda w: (w.state.config.exposure.wb_magenta, w.state.config.exposure.wb_yellow),
            guide=("color", "Color"),
            offer=_DEMO,
        ),
        step(
            LOOK,
            tr("Dust and Scratches"),
            tr(
                "<b>Optical Removal</b> and <b>IR Removal</b> find dust by themselves. <b>Heal</b> paints dust away, "
                "<b>Scratch</b> and <b>Line</b> repair scratches, and <b>Clone</b> copies film over a defect."
            ),
            lambda w: cp(w).retouch_section,
            pre_hook=lambda w: rp(w).show_tab_by_key("retouch"),
            focus=lambda w: cp(w).retouch_sidebar.pick_dust_btn,
            task=tr("Pick Heal and click a dust speck on the picture."),
            watch=lambda w: w.state.config.retouch,
            guide=("retouch", "Retouch"),
            offer=_DEMO,
        ),
        step(
            LOOK,
            tr("Dodge and Burn"),
            tr(
                "Make one area lighter (dodge) or darker (burn). Draw a shape, an oval or a fading card edge, then "
                "drag its Burn slider. {value} shows your marks on the picture.",
                value=_k("toggle_printing_notes"),
            ),
            lambda w: cp(w).local_section,
            task=tr("Draw a mask on the picture with any of the three tools, then drag its Burn or Grade."),
            watch=lambda w: tuple((m.stops, m.grade) for m in w.state.config.local.masks if m.stops or m.grade),
            guide=("local", "Dodge & Burn"),
            offer=_DEMO,
        ),
        step(
            SEEING,
            tr("Before and After"),
            tr(
                "{value} splits the canvas between the default conversion and your edit. Hold {value1} to see the scan as a negative.",
                value=_k("toggle_compare"),
                value1=_k("toggle_negative_peek"),
            ),
            lambda w: w.toolbar.source_choice,
            task=tr("Press {value} for the split. Press it again to close it.", value=_k("toggle_compare")),
            watch=lambda w: w.state.compare_mode,
            offer=_DEMO,
        ),
        step(
            OUTPUT,
            tr("History and Work Prints"),
            tr(
                "Every change is a step in <b>History</b>. Click one to go back, or right-click it to compare it "
                "with now. <b>Work prints</b> ({value}) are versions you keep under a name.",
                value=_k("save_work_print"),
            ),
            lambda w: rp(w).history_panel,
            pre_hook=lambda w: rp(w).show_tab_by_key("history"),
        ),
        step(
            OUTPUT,
            tr("Copy, Paste and Sync"),
            tr(
                "<b>Copy</b> keeps the settings of this frame, and <b>Paste</b> puts them on the selected frames. "
                "<b>Sync</b> shares the settings you pick with other frames of the roll."
            ),
            lambda w: rp(w).sync_btn,
        ),
        step(
            OUTPUT,
            tr("Export"),
            tr("<b>Export</b> opens the Export window. Pick the format, size, border and folder, then click <b>Export</b> in it."),
            lambda w: w.left_panel.export_btn,
        ),
        step(
            OUTPUT,
            tr("You Are Ready"),
            tr(
                "{value} lists every shortcut and {value1} finds any control. Each card's ⓘ opens its guide. "
                "Replay this tour from the ⋯ menu.",
                value=_k("show_shortcuts"),
                value1=_k("command_palette"),
            ),
            lambda w: None,
            pre_hook=lambda w: rp(w).show_tab_by_key("adjust"),
        ),
    ]
