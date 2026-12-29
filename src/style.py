"""Chart font: the first installed of three, otherwise matplotlib's default with smaller text so that it fits."""

import matplotlib
from matplotlib import font_manager

_have = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((n for n in ("Inter", "Arial", "Helvetica") if n in _have), "DejaVu Sans")


def shrink(fig):
    if FONT == "DejaVu Sans":
        for t in fig.findobj(matplotlib.text.Text):
            t.set_fontsize(0.88 * t.get_fontsize())
