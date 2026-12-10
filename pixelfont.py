"""Smoothing for pixel fonts ([ocr] pixel_font). The reader was trained on smooth letters; blocky ones are read
better with their hard edges softened, much as FXAA does for a game. Only the copy of the screen that is read is
changed, never what is shown.

Measured 2026-12-10 on 168 lines in a game's own 10 px font, enlarged 3-6x: 83 % of lines exactly right without,
92 % with. On small ordinary text it does harm (11 px: 51 of 56 lines right without, 42 with), so it is a switch.
"""
import numpy as np
from PIL import Image, ImageFilter

try:
    import cv2          # in the reader's environment: about ten times faster than the same with Pillow
except ImportError:
    cv2 = None

EDGE = 40          # brightness step (0-255) between neighbouring pixels that counts as a hard edge
RADIUS = 0.9       # px of blur there


def smooth(img):
    """A PIL RGB image with its hard edges blurred; flat areas are left exactly as they were."""
    if cv2 is not None:
        a = np.asarray(img)
        lum = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
        cross = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))     # a pixel and its four neighbours
        edges = (cv2.dilate(lum, cross) - cv2.erode(lum, cross)) > EDGE
        out = a.copy()
        cv2.copyTo(cv2.GaussianBlur(a, (5, 5), RADIUS), edges.view(np.uint8), out)
        return Image.fromarray(out)
    lum = np.asarray(img.convert("L"))
    p = np.pad(lum, 1, mode="edge")
    low, high = lum.copy(), lum.copy()
    for near in (p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]):
        np.minimum(low, near, out=low)
        np.maximum(high, near, out=high)
    edges = Image.fromarray(((high - low) > EDGE).astype(np.uint8) * 255)
    return Image.composite(img.filter(ImageFilter.GaussianBlur(RADIUS)), img, edges)
