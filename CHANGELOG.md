# Changelog — pyfug

Gráficos Jenkins-Treadway para el análisis de series temporales: el puerto a
Python de fug (C, Treadway y Guerrero). Registro de defectos en `bugs/`.
Etiquetas de publicación: `v*`.

## Unreleased

**`--format` is honoured (BUG-0011).** The command took `--format png` (or
svg, eps) and always wrote PDF. `diffgraph` takes `fmt=` (pdf by default, as
fug C). Found by the use test of atsw (art-python
docs/ESTUDIO-prueba-de-uso.md, finding 7).

## 2.1.1 — 2026-12-17

**The page of an estimated model: `pyfug.graphics.eqpage`.** Port of fug C's
`lib/equation/eqdraw.c`: the page fue C writes for a model, with the graph of
the residuals and their acf and pacf, the equation typeset as pdflatex
typesets fue's LaTeX file (TeX's spacing between atoms, the standard errors
under the values, the lines broken after a sign) and the table of the
residuals at three standard deviations or more.

- `layout_page` and `layout_equation`: what to draw and where, measured with
  the widths of the standard PDF fonts as the C program measures. The list is
  the one fue C writes in its PDF, to the hundredth of a point, in the 93 runs
  of its battery (eleven are in `tests/data/eqpage`).
- `plot_model_page(eq, residuals, ...)`: the page as a matplotlib figure, for
  PDF, PNG or SVG. Each text is drawn as its outline, fitted to the width it
  was measured with: the page keeps its proportions with whatever fonts the
  machine has.
- The equation is the one `fue.equation.build` gives (fue-python); pyfug does
  not depend on fue: any object with its fields does.

**The axis of an annual series is labelled as fug C labels it (BUG-0010).**
Lines and labels at round years (every 5, or 10, 20, 25... when the labels
would not fit), with `annual_step` and `first_multiple` of `plotsupport.c`,
instead of every 20 years from the first one, which was the convention of fug
1.12. The axis itself does not change.

## 2.1.0 — 2026-11-18

**The two-sided CCF, the suite's one: `pyfug.statistics.ccf` and
`pyfug.graphics.ccf`.** Its drawing was drvarma's (`drvarma.plots.
_draw_ccf_panel`), which drtran and sima borrowed — sima through a private
function. It lives here now, with the suite's other figures, in the format
of the two prototypes Treadway approved (GraphMaker and drvus) that atsw-gui's
C draws with `lib/ccfplot`: lags -K..K, bars, the bands at +-2/sqrt(N), the
dashed vertical at lag 0, the leading series first in the title, Hosking's
portmanteau below labelled P.

- `ccf(w1, w2, lags)`: the two-sided CCF, as drvus' `ccf.c`. drvarma's core
  keeps its own copy (its engines use it and cannot depend on pyfug); a test
  pins the two to the last bit.
- `draw_ccf_panel`, `plot_ccf`, `ccf_default_lags`, `ccf_scale`, `p_label`:
  the panel and its rules, tested against `lib/ccfplot`'s (the default lags,
  the scale steps, the P label). The statistic P is the engines', and comes in
  as a label: it discounts the ARMA parameters of the model behind the
  residuals (drvarma BUG-0015).
- `save_ccf(fig, path)`: the figure in PNG and, in vectors — high definition,
  as the C's EPS — in SVG and PDF.

## 2.0.3 — 2026-11-14

**BUG-0009: importing `pyfug.graphics` no longer chooses matplotlib's
backend.** Without a display, `graphics/engine.py` called
`matplotlib.use("Agg")` on import, which changed the backend for the whole
process: a program that had chosen another one before importing pyfug lost
it (found in the clean install test of atsw 2.1.0 in ten distributions).
Choosing the backend belongs to the process, not to a library: without a
display matplotlib falls back to Agg on its own (`backend_fallback`), and
`MPLBACKEND` is obeyed. The figures do not change.

*Packaging note:* the version is still written twice, in `pyproject.toml` and
`pyfug/__init__.py` (TODO.md); both have been bumped by hand.

## 2.0.2 — 2026-10-15

**Fixes in the plotting engine**
- **BUG-0008:** the statistics line and the histogram axis can leave fug C's
  convention. `plot_series`/`plot_combined(..., percent=False)` write w̄,
  σ̂_w̄ and σ̂_w in the series' own scale, without %, for a level or an
  untransformed series. `plot_histogram(..., density=True)` draws the density
  (area 1) with the axis «densidad». The defaults are still the C's.
- **BUG-0001** (closed): long quarterly axes no longer overlap. It was
  resolved by BUG-0005, 0006 and 0007.
- **BUG-0003:** `diffgraph` dated the differenced series twice. The plotted
  series now keeps the original start, with the lost observations in
  `timeout`.
- **BUG-0004:** importing pyfug no longer rewrites matplotlib's global
  rcParams. The style applies per figure (`jt_style`), and `use_jt_style()`
  opts in globally.


**The forecast graph of fuf: `plot_forecast`.** fufplot.c's `fp_forecast`,
with its two panels (the series with its forecasts and bands, and «ERR»), on
the 324×453 pt canvas, with the same scales, year steps and ticks. It takes
plain arrays, so any engine draws it; fue prepares them with
`fue.forecast.forecast_graph_data`.

**`pyfug.graphics.panels`.** `tj_spines`, `seasonal_lags` and `corr_on_axes`
are axes-level pieces for an engine's own figures. They replace the private
helpers of `fue.plots` that art imported.


**The series + acf/pacf figure has fug C's geometry** (BUG-0007).
`plot_combined` now uses the C canvas in points, its panel positions, font
sizes and line widths, and places the title as GraphMaker does: left-aligned
from 80 % of the series panel. The acf/pacf axis stays adaptive.

**The seasonal year axis is aligned as in fug C** (BUG-0006). The axis
starts at the first period of the series' starting year, with a line and a
label every 2 years from that year. This is the alignment Treadway
corrected. It used to start at the preceding even year, and used a step of 1
in short series.

**Quarterly year labels have two digits, as in GraphMaker** (BUG-0005).
- A quarterly series labels every other year as `96`, `98`, `00`. With full
  years the labels overlapped once a series passed about 25 years.
- Monthly series keep the full year, as Treadway approved, and switch to two
  digits only if the labels would overlap.
- Annual series keep the full year every 20 years.

**Without statsmodels.** ACF, PACF and Ljung-Box are computed in
`pyfug.statistics` with numpy and scipy, with the same formulas as fue's
(`fue.acf`, `fue.pacf`, `fue.ljung_box`): the ACF to 2e-16, the PACF
(Yule-Walker by Durbin-Levinson) to 5e-14, and they also reproduce
statsmodels' `acf(adjusted=…)`, `pacf(method="ywm")` and `acorr_ljungbox`.
statsmodels leaves the dependencies. `jupyter.from_statsmodels_result` still
reads a statsmodels result if one is passed; it never imported the package.

## 2.0.1 — 2026-09-25

**La figura combinada se rompía en TODA serie anual** (BUG-0002). `x_pad` sólo se
asignaba en la rama de frecuencia > 1 y se usaba siempre: `plot_combined` lanzaba
`UnboundLocalError` con cualquier serie de frecuencia 1. La 2.0.0 publicada lo
tiene. El eje anual sigue ahora el convenio de fug C (el origen de los rótulos
es `begyear − outyear`, marcas cada 20 años).

Se estrena el registro de defectos (`bugs/`). Quedan **abiertos**, y esta versión
no los arregla:

* **BUG-0001** — los años del eje se solapan en series trimestrales largas.
* **BUG-0003** — una serie diferenciada con `diffgraph` se fecha dos veces: el
  primer punto se corre d + D·s periodos de más. No afecta a art, que llama a
  `plot_combined` con la serie ya fechada.
* **BUG-0004** — importar pyfug reescribe los `rcParams` globales de matplotlib
  (dpi, tamaño de letra, `savefig.bbox`…) y cambia las figuras de todo lo que se
  dibuje después en el mismo proceso.

*Aviso de empaquetado:* la versión está escrita dos veces, en `pyproject.toml` y
en `pyfug/__init__.py`. Es el defecto que fue corrigió en su BUG-0016 (su
`__version__` se quedó tres versiones atrás); aquí se han subido las dos a mano.

## 2.0.0

Primera versión publicada en PyPI.
