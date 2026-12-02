"""The window's backdrop: the open photo, blurred and more saturated, over the dark ground.
The main window paints it behind the panels and the canvas paints the same image around the photo,
each mapped to window coordinates, so the two meet without a seam."""

import numpy as np
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter

from negpy.desktop.view.styles.theme import THEME

# Size of the copy that bilinear scaling stretches over the window, and the Gaussian blur on it
# (in its pixels): about the blur of the window mockup at a common window size.
BACKDROP_SIZE = (128, 80)
BACKDROP_SIGMA = 7.0
BACKDROP_SATURATION = 1.8
BACKDROP_OPACITY = 0.6
# The blur of the photo under a panel, in screen pixels, and the panels' corner radius (QFrame#glass_card).
PANEL_FROST_SIGMA = 14.0
GLASS_CARD_RADIUS = 16.0


def _to_array(image: QImage) -> np.ndarray:
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = image.width(), image.height()
    rows = np.frombuffer(image.constBits().asstring(image.sizeInBytes()), np.uint8).reshape(h, image.bytesPerLine())
    return rows[:, : w * 4].reshape(h, w, 4)[..., :3].astype(np.float32) / 255.0


def _to_image(rgb: np.ndarray) -> QImage:
    h, w = rgb.shape[:2]
    rgba = np.empty((h, w, 4), np.uint8)
    rgba[..., :3] = np.round(np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
    rgba[..., 3] = 255
    return QImage(rgba.tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def gaussian_blur(rgb: np.ndarray, sigma: float) -> np.ndarray:
    """A separable Gaussian with the edge pixels repeated, so the borders do not darken."""
    if sigma <= 0.0:
        return rgb
    radius = max(1, int(3.0 * sigma + 0.5))
    x = np.arange(-radius, radius + 1, dtype=np.float32)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()
    out = rgb
    for axis in (0, 1):
        pad = [(0, 0)] * out.ndim
        pad[axis] = (radius, radius)
        padded = np.pad(out, pad, mode="edge")
        n = out.shape[axis]
        acc = np.zeros_like(out)
        for k, weight in enumerate(kernel):
            acc += weight * np.take(padded, range(k, k + n), axis=axis)
        out = acc
    return out


def backdrop_image(photo: QImage) -> QImage:
    """An opaque BACKDROP_SIZE image: the photo blurred, saturated and laid at BACKDROP_OPACITY over bg_dark."""
    w, h = BACKDROP_SIZE
    small = photo.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    rgb = gaussian_blur(_to_array(small), BACKDROP_SIGMA)
    # CSS saturate(): the Rec. 709 luminance holds, the distance from it grows.
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    vivid = np.clip(luma[..., None] + (rgb - luma[..., None]) * BACKDROP_SATURATION, 0.0, 1.0)
    ground = QColor(THEME.bg_dark)
    base = np.array([ground.redF(), ground.greenF(), ground.blueF()], np.float32)
    return _to_image(base + (vivid - base) * BACKDROP_OPACITY)


def frosted_image(image: QImage, sigma_px: float) -> QImage:
    """*image* blurred by *sigma_px* of its own pixels: the photo seen through a panel."""
    return _to_image(gaussian_blur(_to_array(image), sigma_px))


def paint_backdrop(painter: QPainter, image: QImage | None, window_rect: QRectF) -> None:
    """Fill the painter's device with the backdrop stretched over *window_rect* (the window in local coordinates)."""
    if image is None:
        painter.fillRect(painter.viewport(), QColor(THEME.bg_dark))
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(window_rect, image)
    painter.restore()
