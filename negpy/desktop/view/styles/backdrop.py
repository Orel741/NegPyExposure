"""The window's backdrop: the open photo, blurred and more saturated, over the dark ground.
The main window paints it behind the panels and the canvas paints the same image around the photo,
each mapped to window coordinates, so the two meet without a seam."""

import numpy as np
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter

from negpy.desktop.view.styles.theme import THEME

# Size of the tiny copy that bilinear scaling stretches over the window: small enough to blur.
BACKDROP_SIZE = (16, 12)
BACKDROP_SATURATION = 1.8
BACKDROP_OPACITY = 0.6


def backdrop_image(photo: QImage) -> QImage:
    """An opaque BACKDROP_SIZE image: the photo saturated and laid at BACKDROP_OPACITY over bg_dark."""
    w, h = BACKDROP_SIZE
    small = photo.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    small = small.convertToFormat(QImage.Format.Format_RGBA8888)
    rgb = np.frombuffer(small.constBits().asstring(small.sizeInBytes()), np.uint8).reshape(h, small.bytesPerLine() // 4, 4)[:, :w, :3]
    rgb = rgb.astype(np.float32) / 255.0
    # CSS saturate(): the Rec. 709 luminance holds, the distance from it grows.
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    vivid = np.clip(luma[..., None] + (rgb - luma[..., None]) * BACKDROP_SATURATION, 0.0, 1.0)
    ground = QColor(THEME.bg_dark)
    base = np.array([ground.redF(), ground.greenF(), ground.blueF()], np.float32)
    out = base + (vivid - base) * BACKDROP_OPACITY
    rgba = np.empty((h, w, 4), np.uint8)
    rgba[..., :3] = np.round(out * 255.0).astype(np.uint8)
    rgba[..., 3] = 255
    return QImage(rgba.tobytes(), w, h, w * 4, QImage.Format.Format_RGBA8888).copy()


def paint_backdrop(painter: QPainter, image: QImage | None, window_rect: QRectF) -> None:
    """Fill the painter's device with the backdrop stretched over *window_rect* (the window in local coordinates)."""
    if image is None:
        painter.fillRect(painter.viewport(), QColor(THEME.bg_dark))
        return
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawImage(window_rect, image)
    painter.restore()
