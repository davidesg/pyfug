#!/usr/bin/env python3
"""BUG-0010: los rótulos del eje de una serie anual no son los de fug C.

fug C (atsw-gui lib/fugplot: series_panel, annual_step, first_multiple) pone
las líneas y los rótulos de una serie anual en años redondos: cada 5, o cada
10, 20, 25... si no caben. pyfug los ponía cada 20 años desde el primero
(1766, 1786...), que era el convenio de fug 1.12 con gnuplot.

El caso: 258 datos anuales desde 1766. fug C rotula 1780, 1800, ..., 2020.
Sale con 1 mientras pyfug rotule otra cosa, con 0 cuando coincida.
"""
import sys

import matplotlib
matplotlib.use("Agg")
import numpy as np

from pyfug import Tseries, plot_combined

rng = np.random.default_rng(1)
ser = Tseries(name="SYN", nobs=258, freq=1, begyear=1766, begtime=1,
              data=rng.normal(0.0, 1.0, 258))
fig = plot_combined(ser)
fig.canvas.draw()
ax = max(fig.axes, key=lambda a: a.get_position().width)
labels = [t.get_text() for t in ax.get_xticklabels() if t.get_text()]
want = [str(y) for y in range(1780, 2021, 20)]
print("pyfug:", " ".join(labels))
print("fug C:", " ".join(want))
sys.exit(0 if labels == want else 1)
