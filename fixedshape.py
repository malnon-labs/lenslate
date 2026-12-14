"""Fixed input sizes for the OCR models on graphics cards older than the RTX 20 / GTX 16 series.

On those cards cuDNN prepares again for 1.9 s every time a model gets an input of a new size, and ONNX Runtime keeps
only the latest one, so reading a screen (a different width in nearly every batch of lines) took 4-14 s. With the size
always the same it is faster than the processor (GTX 1050, 2026-12-09).

These wrap a model's session (a function: input array -> output array). What fits is padded a little to a fixed size
and the output cut back; what does not goes to the processor's session, never resized or cut to fit. Padding changes
what the models answer, so there is as little of it as possible (measured on 200 recorded game screens, 2026-12-10).
"""
import numpy as np

# widths (px at the reader's 48 px line height) a batch of lines is rounded up to, one model copy each. A single width
# of 448 changed 286 of 1983 lines; steps of 64 change 43. A piece of a line (MAX_RATIO 9) is at most ~440
REC_WIDTHS = (320, 384, 448)
DET_SHAPE = (1152, 1984)    # height, width: a 1920 x 1080 area with its margin, in the finder's steps of 32
# the finder only takes areas that fill this much of its shape: filling 95-100% lost 0 of 1071 text boxes,
# 70-95% lost 3%, under half lost 10%
DET_MIN_FILL = 0.95


class _Fixed:
    def __init__(self, gpu, make_cpu):
        self.gpu, self._make_cpu, self._cpu_session = gpu, make_cpu, None

    def cpu(self, x):
        if self._cpu_session is None:
            self._cpu_session = self._make_cpu()
        return self._cpu_session(x)

    def __getattr__(self, name):    # everything else the session offers
        if name == "gpu":
            raise AttributeError(name)
        return getattr(self.gpu, name)


class FixedRec(_Fixed):
    """The reader: input (lines, 3, 48, width), output (lines, steps, letters). Always `batch` lines, at the next of
    `widths`: zeros to the right of a line are what RapidOCR itself pads a short line with, and empty rows are dropped.
    Each width has its own session (make_gpu; the first one takes `gpu`), so none ever sees a second size."""

    def __init__(self, gpu, make_gpu, make_cpu, batch=6, widths=REC_WIDTHS):
        super().__init__(gpu, make_cpu)
        self.batch, self.widths, self._make_gpu = batch, widths, make_gpu
        self.sessions = {}

    def _session(self, width):
        if width not in self.sessions:
            self.sessions[width] = self._make_gpu() if self.sessions else self.gpu
        return self.sessions[width]

    def __call__(self, x):
        n, c, h, w = x.shape
        width = next((v for v in self.widths if w <= v), None)
        if width is None or n == 0:     # no lines, or an uncut wide line: squeezed, it would read as garbage
            return self.cpu(x)
        session = self._session(width)
        out = []
        for i in range(0, n, self.batch):
            part = x[i:i + self.batch]
            full = np.zeros((self.batch, c, h, width), x.dtype)
            full[:len(part), :, :, :w] = part
            out.append(session(full)[:len(part)])
        return np.concatenate(out)


class FixedDet(_Fixed):
    """The text finder: input (1, 3, height, width), output a map of the same height and width."""

    def __init__(self, gpu, make_cpu, shape=DET_SHAPE, min_fill=DET_MIN_FILL):
        super().__init__(gpu, make_cpu)
        self.shape, self.min_fill = shape, min_fill

    def __call__(self, x):
        n, c, h, w = x.shape
        H, W = self.shape
        if n != 1 or h > H or w > W or h * w < self.min_fill * H * W:
            return self.cpu(x)
        # the little that is missing is filled with a mirrored strip of the area itself, which the finder minds less
        # than a blank one
        full = np.pad(x, ((0, 0), (0, 0), (0, H - h), (0, W - w)), mode="symmetric")
        return self.gpu(full)[..., :h, :w]
