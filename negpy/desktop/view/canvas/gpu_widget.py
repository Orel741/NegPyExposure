import struct
import sys
from typing import Any, List, Optional, Tuple

import numpy as np
import wgpu  # type: ignore
from PyQt6.QtCore import QEvent, QPoint, QTimer
from PyQt6.QtGui import QColor, QImage, QPalette
from PyQt6.QtWidgets import QVBoxLayout, QWidget
from negpy.desktop.view.styles.theme import THEME
from rendercanvas.pyqt6 import RenderCanvas

from negpy.infrastructure.display.color_mgmt import get_display_lut
from negpy.infrastructure.display.color_spaces import WORKING_COLOR_SPACE
from negpy.infrastructure.display.icc_lut import DEFAULT_LUT_SIZE
from negpy.kernel.system.logging import get_logger

logger = get_logger(__name__)

# Panels the canvas frosts the photo under (FROST_RECTS at most), and the taps of that blur.
FROST_RECTS = 8
FROST_TAPS = 48
# Bytes of RenderUniforms: rect, transform, filt, frost and the rects, each a vec4 of f32.
_UNIFORM_SIZE = 16 * (4 + FROST_RECTS)


class GPUCanvasWidget(QWidget):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(0, 0, 0, 0)

        self.canvas = RenderCanvas(parent=self)
        self.canvas.setStyleSheet(f"background-color: {THEME.canvas_bg_black};")
        self.layout().addWidget(self.canvas)

        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(THEME.canvas_bg_black))
        self.setPalette(pal)
        self.setAutoFillBackground(True)

        self.device: Optional[Any] = None
        self.context: Optional[Any] = None
        self.render_pipeline: Optional[Any] = None
        self.current_texture_view: Optional[Any] = None
        self.uniform_buffer: Optional[Any] = None
        self.image_size: Tuple[int, int] = (1, 1)
        self.format: str = ""

        # Working-space to display-profile LUT (3D texture plus linear sampler). Re-uploaded when
        # the monitor profile changes, for example when the window moves to another screen. None
        # monitor bytes means an sRGB display.
        self.lut_view: Optional[Any] = None
        self.lut_sampler: Optional[Any] = None
        self._monitor_icc_bytes: Optional[bytes] = None
        self._working_color_space: str = WORKING_COLOR_SPACE
        self._proof: Optional[tuple] = None
        # Identity of the LUT currently uploaded, so a settled frame re-uploads nothing.
        self._lut_key: Optional[tuple] = None
        # Grid size of that LUT; the proof and display LUTs do not share one.
        self._lut_n: int = DEFAULT_LUT_SIZE

        self.zoom: float = 1.0
        self.pan_x: float = 0.0
        self.pan_y: float = 0.0
        self._bg: Tuple[float, float, float] = (0.02, 0.02, 0.02)
        # The window backdrop (styles/backdrop.py) drawn around the photo instead of _bg, in window coordinates.
        self._backdrop_on = False
        self._backdrop_image: Optional[QImage] = None
        self._backdrop_view: Optional[Any] = None
        self._backdrop_sampler: Optional[Any] = None
        self._backdrop_pipeline: Optional[Any] = None
        self._backdrop_layout: Optional[Any] = None
        self._backdrop_uniform: Optional[Any] = None
        # Logical px kept clear on every side of the fit area.
        self.fit_margin: float = 0.0
        # Logical px that panels cover on each side (left, top, right, bottom), as in CanvasOverlay.view_insets.
        self.view_insets: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        # Panel rectangles (left, top, right, bottom, logical px) where the photo shows frosted.
        self.frost_rects: List[Tuple[float, float, float, float]] = []
        self.frost_sigma: float = 0.0
        self.frost_radius: float = 0.0

        # Debounce resize to prevent context thrashing
        self.resize_timer = QTimer()
        self.resize_timer.setSingleShot(True)
        self.resize_timer.setInterval(50)
        self.resize_timer.timeout.connect(self._perform_resize)
        self._force_drawing = False

    def _configure_context(self) -> None:
        """
        Helper to configure the WebGPU context, trying available alpha modes
        to handle platform-specific constraints (e.g. 'opaque' vs 'premultiplied').
        """
        if not self.context or not self.device:
            return

        modes = ["premultiplied", "opaque"]
        last_error = None

        for mode in modes:
            try:
                self.context.configure(device=self.device, format=self.format, alpha_mode=mode)
                return
            except Exception as e:
                last_error = e

        if last_error:
            raise last_error

    def initialize_gpu(self, device: Any, adapter: Any) -> None:
        self.device = device
        self.context = self.canvas.get_context("wgpu")

        self.format = self.context.get_preferred_format(adapter).replace("-srgb", "")
        self._configure_context()

        # Uniform buffer: 3 * vec4<f32>
        self.uniform_buffer = self.device.create_buffer(size=_UNIFORM_SIZE, usage=wgpu.BufferUsage.UNIFORM | wgpu.BufferUsage.COPY_DST)
        self._upload_display_lut()
        self._create_render_pipeline(self.format)
        self._create_backdrop_pipeline(self.format)
        self._upload_backdrop()

        # Initial clear
        self.canvas.request_draw(self._draw_frame)

    def set_monitor_profile(self, monitor_icc_bytes: Optional[bytes]) -> None:
        """Update the display profile and re-upload the working→display LUT.

        Called when the monitor profile is first detected or changes (screen move).
        No-op until the GPU device exists; `initialize_gpu` builds the first LUT.
        """
        if monitor_icc_bytes == self._monitor_icc_bytes:
            return
        self._monitor_icc_bytes = monitor_icc_bytes
        if self.device is not None:
            self._upload_display_lut()
            self._lut_key = (self._working_color_space, monitor_icc_bytes, self._proof)
            self.canvas.request_draw(self._draw_frame)

    def set_display_transform(self, working_color_space: str, monitor_icc_bytes: Optional[bytes], proof: Optional[tuple]) -> None:
        """Point the shader at the LUT for the current display state.

        ``proof`` folds the preview soft proof into the same LUT, so a rendered
        texture reaches the screen without ever coming back to the host.
        """
        key = (working_color_space, monitor_icc_bytes, proof)
        if key == self._lut_key:
            return
        self._lut_key = key
        self._working_color_space = working_color_space
        self._monitor_icc_bytes = monitor_icc_bytes
        self._proof = proof
        if self.device is not None:
            self._upload_display_lut()

    def _upload_display_lut(self) -> None:
        """Build and upload the working-space → display-profile 3D LUT used at
        display time.

        The destination is the monitor profile (`self._monitor_icc_bytes`, or sRGB
        when None), with the soft proof folded in when one is active. On any failure
        an identity LUT is uploaded so the binding always exists and display is a
        pass-through.

        Stored as rgba16float: 8-bit texels would quantize the proof away, and f32 is
        not filterable in core WebGPU.
        """
        try:
            lut = get_display_lut(self._working_color_space, self._monitor_icc_bytes, self._proof)
        except Exception as e:
            logger.warning("Display LUT build failed, using identity: %s", e)
            lut = None

        if lut is None:
            # Identity ramp: texel value == its normalized coordinate.
            n = DEFAULT_LUT_SIZE
            axis = np.linspace(0.0, 1.0, n, dtype=np.float32)
            r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
            lut = np.stack((r, g, b), axis=-1).astype(np.float32)
        n = lut.shape[0]
        self._lut_n = n

        # Reorder to (b, g, r, c) so the fastest data axis (r) maps to texture width.
        arr = np.ascontiguousarray(lut.transpose(2, 1, 0, 3))
        rgba = np.ones((n, n, n, 4), dtype=np.float16)
        rgba[..., :3] = arr.astype(np.float16)
        rgba = np.ascontiguousarray(rgba)

        lut_tex = self.device.create_texture(
            size=(n, n, n),
            dimension=wgpu.TextureDimension.d3,
            format=wgpu.TextureFormat.rgba16float,
            usage=wgpu.TextureUsage.TEXTURE_BINDING | wgpu.TextureUsage.COPY_DST,
        )
        self.device.queue.write_texture(
            {"texture": lut_tex},
            rgba,
            {"bytes_per_row": n * 8, "rows_per_image": n},
            (n, n, n),
        )
        self.lut_view = lut_tex.create_view(dimension=wgpu.TextureViewDimension.d3)
        self.lut_sampler = self.device.create_sampler(
            mag_filter=wgpu.FilterMode.linear,
            min_filter=wgpu.FilterMode.linear,
            address_mode_u=wgpu.AddressMode.clamp_to_edge,
            address_mode_v=wgpu.AddressMode.clamp_to_edge,
            address_mode_w=wgpu.AddressMode.clamp_to_edge,
        )

    def presents_to_screen(self) -> bool:
        """True when the frame goes to a native surface of its own, which the overlay
        must punch an alpha hole to reveal.

        rendercanvas picks a *bitmap* present on Qt: the frame is blitted into the
        shared backing store by the widget's own paintEvent, and a hole punched over
        it erases the frame instead of revealing anything.
        """
        sub = getattr(self.canvas, "_subwidget", self.canvas)
        return bool(getattr(sub, "_present_to_screen", False))

    def set_transform(self, zoom: float, px: float, py: float) -> None:
        self.zoom = zoom
        self.pan_x = px
        self.pan_y = py
        self.canvas.request_draw(self._draw_frame)

    def update_texture(self, tex_wrapper: Any) -> None:
        self.current_texture_view = tex_wrapper.view
        self.image_size = (tex_wrapper.width, tex_wrapper.height)
        self.canvas.request_draw(self._draw_frame)

    def set_background_color(self, r: float, g: float, b: float, backdrop: bool = False) -> None:
        self._bg = (r, g, b)
        self._backdrop_on = backdrop
        hex_color = "#{:02x}{:02x}{:02x}".format(int(r * 255), int(g * 255), int(b * 255))
        self.canvas.setStyleSheet(f"background-color: {hex_color};")
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(hex_color))
        self.setPalette(pal)
        self.canvas.request_draw(self._draw_frame)

    def set_backdrop(self, image: Optional[QImage]) -> None:
        self._backdrop_image = image
        if self.device is not None:
            self._upload_backdrop()
            self.canvas.request_draw(self._draw_frame)

    def _upload_backdrop(self) -> None:
        image = self._backdrop_image
        if image is None or image.isNull():
            self._backdrop_view = None
            return
        image = image.convertToFormat(QImage.Format.Format_RGBA8888)
        w, h = image.width(), image.height()
        rows = np.frombuffer(image.constBits().asstring(image.sizeInBytes()), np.uint8).reshape(h, image.bytesPerLine())
        data = np.ascontiguousarray(rows[:, : w * 4])
        tex = self.device.create_texture(
            size=(w, h, 1),
            format=wgpu.TextureFormat.rgba8unorm,
            usage=wgpu.TextureUsage.TEXTURE_BINDING | wgpu.TextureUsage.COPY_DST,
        )
        self.device.queue.write_texture({"texture": tex}, data, {"bytes_per_row": w * 4, "rows_per_image": h}, (w, h, 1))
        self._backdrop_view = tex.create_view()

    def _create_backdrop_pipeline(self, format: str) -> None:
        # Pixel position plus the widget's offset in the window, over the window size, samples the
        # backdrop exactly where the main window paints the same pixel.
        shader = self.device.create_shader_module(
            code="""
            struct Map { offset_size: vec4<f32> };
            @group(0) @binding(0) var tex: texture_2d<f32>;
            @group(0) @binding(1) var samp: sampler;
            @group(0) @binding(2) var<uniform> map: Map;

            @vertex
            fn vs_main(@builtin(vertex_index) i: u32) -> @builtin(position) vec4<f32> {
                var p = array<vec2<f32>, 4>(vec2<f32>(-1.0, 1.0), vec2<f32>(1.0, 1.0), vec2<f32>(-1.0, -1.0), vec2<f32>(1.0, -1.0));
                return vec4<f32>(p[i], 0.0, 1.0);
            }

            @fragment
            fn fs_main(@builtin(position) pos: vec4<f32>) -> @location(0) vec4<f32> {
                let uv = (pos.xy + map.offset_size.xy) / map.offset_size.zw;
                return vec4<f32>(textureSampleLevel(tex, samp, uv, 0.0).rgb, 1.0);
            }
            """
        )
        self._backdrop_layout = self.device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {"sample_type": wgpu.TextureSampleType.float, "view_dimension": wgpu.TextureViewDimension.d2},
                },
                {"binding": 1, "visibility": wgpu.ShaderStage.FRAGMENT, "sampler": {"type": wgpu.SamplerBindingType.filtering}},
                {
                    "binding": 2,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "buffer": {"type": wgpu.BufferBindingType.uniform, "min_binding_size": 16},
                },
            ]
        )
        self._backdrop_pipeline = self.device.create_render_pipeline(
            layout=self.device.create_pipeline_layout(bind_group_layouts=[self._backdrop_layout]),
            vertex={"module": shader, "entry_point": "vs_main"},
            primitive={"topology": wgpu.PrimitiveTopology.triangle_strip, "strip_index_format": wgpu.IndexFormat.uint32},
            fragment={"module": shader, "entry_point": "fs_main", "targets": [{"format": format}]},
        )
        self._backdrop_uniform = self.device.create_buffer(size=16, usage=wgpu.BufferUsage.UNIFORM | wgpu.BufferUsage.COPY_DST)
        self._backdrop_sampler = self.device.create_sampler(
            mag_filter=wgpu.FilterMode.linear,
            min_filter=wgpu.FilterMode.linear,
            address_mode_u=wgpu.AddressMode.clamp_to_edge,
            address_mode_v=wgpu.AddressMode.clamp_to_edge,
        )

    def _draw_backdrop(self, pass_enc: Any) -> None:
        if not (self._backdrop_on and self._backdrop_view is not None and self._backdrop_pipeline is not None):
            return
        window = self.window()
        dpr = self.devicePixelRatioF()
        top_left = self.mapTo(window, QPoint(0, 0))
        self.device.queue.write_buffer(
            self._backdrop_uniform,
            0,
            struct.pack("ffff", top_left.x() * dpr, top_left.y() * dpr, max(1.0, window.width() * dpr), max(1.0, window.height() * dpr)),
        )
        bind_group = self.device.create_bind_group(
            layout=self._backdrop_layout,
            entries=[
                {"binding": 0, "resource": self._backdrop_view},
                {"binding": 1, "resource": self._backdrop_sampler},
                {"binding": 2, "resource": {"buffer": self._backdrop_uniform, "offset": 0, "size": 16}},
            ],
        )
        pass_enc.set_pipeline(self._backdrop_pipeline)
        pass_enc.set_bind_group(0, bind_group)
        pass_enc.draw(4, 1, 0, 0)

    def clear(self) -> None:
        self.current_texture_view = None
        self.canvas.request_draw(self._draw_frame)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Bitmap present paints the last frame stretched to the new size until a new one lands.
        if self.current_texture_view is not None and not self._force_drawing:
            self._force_drawing = True
            try:
                self._draw_now()
            finally:
                self._force_drawing = False
        self.resize_timer.start()

    def _draw_now(self) -> None:
        """Draw and present synchronously. On macOS a bitmap present skips force_draw, which pumps
        the event loop there: a resize mid-click then hands the window to a native drag."""
        sub = getattr(self.canvas, "_subwidget", None)
        if sub is None or sys.platform != "darwin" or self.presents_to_screen():
            self.canvas.force_draw()
            return
        sub._draw_and_present(force_sync=True)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            # A move to a screen with another scale factor delivers no resize, and only the render
            # widget's resizeEvent (which ignores its argument) recomputes its physical size.
            subwidget = getattr(self.canvas, "_subwidget", None)
            if subwidget is not None:
                subwidget.resizeEvent(None)
            self.resize_timer.start()
        return super().event(event)

    def _perform_resize(self) -> None:
        if self.device and self.context:
            try:
                self._configure_context()

                if self.current_texture_view:
                    self.canvas.request_draw(self._draw_frame)
            except Exception as e:
                logger.error(f"Failed to reconfigure WebGPU context on resize: {e}")

    def _create_render_pipeline(self, format: str) -> None:
        shader_source = (
            f"const FROST_TAPS: i32 = {FROST_TAPS};\n"
            + """
        struct RenderUniforms {
            rect: vec4<f32>,
            transform: vec4<f32>, // x: zoom, y: pan_x, z: pan_y, w: LUT grid size
            filt: vec4<f32>,      // x: image pixels per screen pixel
            frost: vec4<f32>,     // x: rect count, y: blur sigma, z: corner radius (device px)
            frost_rects: array<vec4<f32>, 8>  // left, top, right, bottom (device px)
        };
        @group(0) @binding(1) var<uniform> params: RenderUniforms;

        struct VertexOutput {
            @builtin(position) pos: vec4<f32>,
            @location(0) uv: vec2<f32>,
        };

        @vertex
        fn vs_main(@builtin(vertex_index) in_vertex_index: u32) -> VertexOutput {
            var positions = array<vec2<f32>, 4>(
                vec2<f32>(-1.0, 1.0), vec2<f32>(1.0, 1.0),
                vec2<f32>(-1.0, -1.0), vec2<f32>(1.0, -1.0)
            );
            var uvs = array<vec2<f32>, 4>(
                vec2<f32>(0.0, 0.0), vec2<f32>(1.0, 0.0),
                vec2<f32>(0.0, 1.0), vec2<f32>(1.0, 1.0)
            );

            let ndc_pos = positions[in_vertex_index];
            let zoom = params.transform.x;
            let pan = params.transform.yz;

            // 1. Fit to baseline (Centered)
            let base_pos = vec2<f32>(
                (ndc_pos.x + 1.0) * 0.5 * params.rect.z + params.rect.x,
                (ndc_pos.y - 1.0) * 0.5 * params.rect.w + params.rect.y
            );

            // 2. Zoom and Pan relative to center of viewport
            let final_pos = base_pos * zoom + vec2<f32>(pan.x, -pan.y) * 2.0;

            var out: VertexOutput;
            out.pos = vec4<f32>(final_pos, 0.0, 1.0);
            out.uv = uvs[in_vertex_index];
            return out;
        }

        @group(0) @binding(0) var tex: texture_2d<f32>;
        @group(0) @binding(2) var lut_tex: texture_3d<f32>;
        @group(0) @binding(3) var lut_samp: sampler;

        // Working-space → display-profile LUT grid size, uploaded per LUT: the soft
        // proof uses a finer grid than the plain display transform.
        fn lut_coord(v: f32, n: f32) -> f32 {
            // Map a [0,1] value to the texture coord at the matching texel center.
            return (0.5 + clamp(v, 0.0, 1.0) * (n - 1.0)) / n;
        }

        fn cubic(v: f32) -> f32 {
            let a = 0.5;
            let x = abs(v);
            if (x < 1.0) {
                return 1.5 * x * x * x - 2.5 * x * x + 1.0;
            } else if (x < 2.0) {
                return -0.5 * x * x * x + 2.5 * x * x - 4.0 * x + 2.0;
            }
            return 0.0;
        }

        // Minification path. Bicubic reads a 4x4 window of a much denser grid, so it
        // is no more correct than bilinear there and costs four times the taps.
        fn textureSampleBilinear(uv: vec2<f32>) -> vec4<f32> {
            let dims = textureDimensions(tex);
            let fdims = vec2<f32>(f32(dims.x), f32(dims.y));
            let pixel = uv * fdims - 0.5;
            let ipos = floor(pixel);
            let fpos = fract(pixel);

            var col = vec4<f32>(0.0);
            for (var y = 0; y <= 1; y++) {
                for (var x = 0; x <= 1; x++) {
                    let coord = clamp(vec2<i32>(ipos + vec2<f32>(f32(x), f32(y))), vec2<i32>(0), vec2<i32>(dims) - 1);
                    let wx = select(1.0 - fpos.x, fpos.x, x == 1);
                    let wy = select(1.0 - fpos.y, fpos.y, y == 1);
                    col += textureLoad(tex, coord, 0) * (wx * wy);
                }
            }
            return col;
        }

        fn textureSampleBicubic(uv: vec2<f32>) -> vec4<f32> {
            let dims = textureDimensions(tex);
            let fdims = vec2<f32>(f32(dims.x), f32(dims.y));

            let pixel = uv * fdims - 0.5;
            let ipos = floor(pixel);
            let fpos = fract(pixel);

            var col = vec4<f32>(0.0);

            for (var y = -1; y <= 2; y++) {
                for (var x = -1; x <= 2; x++) {
                    let offset = vec2<f32>(f32(x), f32(y));
                    let coord = vec2<i32>(ipos + offset);

                    let c = clamp(coord, vec2<i32>(0), vec2<i32>(dims) - 1);

                    let weight = cubic(f32(x) - fpos.x) * cubic(f32(y) - fpos.y);
                    col += textureLoad(tex, c, 0) * weight;
                }
            }
            return col;
        }

        fn under_panel(p: vec2<f32>) -> bool {
            let r = params.frost.z;
            for (var i = 0; i < i32(params.frost.x); i++) {
                let b = params.frost_rects[i];
                let c = (b.xy + b.zw) * 0.5;
                let q = abs(p - c) - ((b.zw - b.xy) * 0.5 - vec2<f32>(r));
                if (length(max(q, vec2<f32>(0.0))) + min(max(q.x, q.y), 0.0) <= r) {
                    return true;
                }
            }
            return false;
        }

        // A Gaussian of frost.y device px read on a golden-angle spiral: the photo seen through a panel.
        fn frosted(uv: vec2<f32>) -> vec4<f32> {
            let dims = vec2<f32>(textureDimensions(tex));
            let sigma = params.frost.y / max(params.filt.x, 1e-3);
            let reach = 2.5 * sigma;
            var acc = vec4<f32>(0.0);
            var total = 0.0;
            for (var i = 0; i < FROST_TAPS; i++) {
                let t = (f32(i) + 0.5) / f32(FROST_TAPS);
                let d = reach * sqrt(t);
                let a = f32(i) * 2.39996323;
                let w = exp(-0.5 * (d / sigma) * (d / sigma));
                acc += textureSampleBilinear(uv + vec2<f32>(cos(a), sin(a)) * d / dims) * w;
                total += w;
            }
            return acc / total;
        }

        @fragment
        fn fs_main(in: VertexOutput) -> @location(0) vec4<f32> {
            // filt.x >= 1 = magnifying, the only regime the extra taps buy anything.
            // Must be if/else: assigning one then overwriting runs both.
            var col: vec4<f32>;
            if (params.frost.x > 0.0 && under_panel(in.pos.xy)) {
                col = frosted(in.uv);
            } else if (params.filt.x >= 1.0) {
                col = textureSampleBicubic(in.uv);
            } else {
                col = textureSampleBilinear(in.uv);
            }
            let n = params.transform.w;
            let coord = vec3<f32>(lut_coord(col.r, n), lut_coord(col.g, n), lut_coord(col.b, n));
            let mapped = textureSampleLevel(lut_tex, lut_samp, coord, 0.0).rgb;
            return vec4<f32>(mapped, col.a);
        }
        """
        )
        shader = self.device.create_shader_module(code=shader_source)
        self.bind_group_layout = self.device.create_bind_group_layout(
            entries=[
                {
                    "binding": 0,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.unfilterable_float,
                        "view_dimension": wgpu.TextureViewDimension.d2,
                    },
                },
                {
                    "binding": 1,
                    "visibility": wgpu.ShaderStage.VERTEX | wgpu.ShaderStage.FRAGMENT,
                    "buffer": {
                        "type": wgpu.BufferBindingType.uniform,
                        "min_binding_size": _UNIFORM_SIZE,
                    },
                },
                {
                    "binding": 2,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "texture": {
                        "sample_type": wgpu.TextureSampleType.float,
                        "view_dimension": wgpu.TextureViewDimension.d3,
                    },
                },
                {
                    "binding": 3,
                    "visibility": wgpu.ShaderStage.FRAGMENT,
                    "sampler": {"type": wgpu.SamplerBindingType.filtering},
                },
            ]
        )
        self.render_pipeline = self.device.create_render_pipeline(
            layout=self.device.create_pipeline_layout(bind_group_layouts=[self.bind_group_layout]),
            vertex={"module": shader, "entry_point": "vs_main"},
            primitive={
                "topology": wgpu.PrimitiveTopology.triangle_strip,
                "strip_index_format": wgpu.IndexFormat.uint32,
            },
            fragment={
                "module": shader,
                "entry_point": "fs_main",
                "targets": [{"format": format}],
            },
        )

    def _frost_uniform(self, dpr: float) -> List[float]:
        rects = self.frost_rects[:FROST_RECTS]
        values = [float(len(rects)), self.frost_sigma * dpr, self.frost_radius * dpr, 0.0]
        for rect in rects:
            values.extend(v * dpr for v in rect)
        return values + [0.0] * (4 * (FROST_RECTS - len(rects)))

    def set_frost(self, rects: List[Tuple[float, float, float, float]], sigma: float, radius: float) -> None:
        self.frost_rects = list(rects)
        self.frost_sigma = sigma
        self.frost_radius = radius
        self.canvas.request_draw(self._draw_frame)

    def _draw_frame(self) -> None:
        if not self.render_pipeline or not self.context:
            return

        try:
            current_tex = self.context.get_current_texture()
        except (RuntimeError, wgpu.GPUError) as exc:
            # Swapchain unavailable during resize, so skip the frame
            logger.debug("swapchain unavailable during resize: %s", exc)
            return

        if current_tex is None:
            return

        enc = self.device.create_command_encoder()
        pass_enc = enc.begin_render_pass(
            color_attachments=[
                {
                    "view": current_tex.create_view(),
                    "load_op": wgpu.LoadOp.clear,
                    "store_op": wgpu.StoreOp.store,
                    "clear_value": (*self._bg, 1),
                }
            ]
        )
        self._draw_backdrop(pass_enc)

        if self.current_texture_view:
            ww, wh = float(current_tex.width), float(current_tex.height)
            iw, ih = float(self.image_size[0]), float(self.image_size[1])

            dpr = self.devicePixelRatioF()
            margin_px = 2.0 * self.fit_margin * dpr
            left, top, right, bottom = (v * dpr for v in self.view_insets)
            aw, ah = ww - left - right, wh - top - bottom
            r = min(max(1.0, aw - margin_px) / iw, max(1.0, ah - margin_px) / ih)
            # The viewport center's offset from the widget center, in the pan's units.
            shift_x = (left - right) / (2.0 * ww)
            shift_y = (top - bottom) / (2.0 * wh)
            nw, nh = iw * r, ih * r

            nx = (ww - nw) / 2.0
            ny = (wh - nh) / 2.0

            self.device.queue.write_buffer(
                self.uniform_buffer,
                0,
                struct.pack(
                    f"{12 + 4 + 4 * FROST_RECTS}f",
                    (nx / ww) * 2.0 - 1.0,
                    1.0 - (ny / wh) * 2.0,
                    (nw / ww) * 2.0,
                    (nh / wh) * 2.0,
                    self.zoom,
                    self.pan_x + shift_x,
                    self.pan_y + shift_y,
                    float(self._lut_n),
                    # Screen pixels per image pixel: r fits the image, zoom scales it.
                    r * self.zoom,
                    0.0,
                    0.0,
                    0.0,
                    *self._frost_uniform(dpr),
                ),
            )

            try:
                bind_group = self.device.create_bind_group(
                    layout=self.bind_group_layout,
                    entries=[
                        {"binding": 0, "resource": self.current_texture_view},
                        {
                            "binding": 1,
                            "resource": {
                                "buffer": self.uniform_buffer,
                                "offset": 0,
                                "size": _UNIFORM_SIZE,
                            },
                        },
                        {"binding": 2, "resource": self.lut_view},
                        {"binding": 3, "resource": self.lut_sampler},
                    ],
                )
            except (RuntimeError, wgpu.GPUError) as exc:
                # The engine's texture pool can destroy a size it no longer needs (e.g. a
                # border/crop change resizes the paper texture) one render generation after
                # update_texture() last handed this widget a view onto it. A stray repaint
                # (resize/expose) landing in that window would otherwise raise here; skip
                # this one frame like the swapchain-unavailable case above -- the next real
                # frame calls update_texture() with a fresh view and self-heals.
                logger.debug("stale texture view during draw: %s", exc)
                bind_group = None

            if bind_group is not None:
                pass_enc.set_pipeline(self.render_pipeline)
                pass_enc.set_bind_group(0, bind_group)
                pass_enc.draw(4, 1, 0, 0)

        pass_enc.end()
        self.device.queue.submit([enc.finish()])
