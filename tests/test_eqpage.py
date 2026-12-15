"""pyfug.graphics.eqpage: the page of a model, laid out as fue C lays it."""

import io
import json
import pathlib
from types import SimpleNamespace

import numpy as np
import pytest

from pyfug import Tseries
from pyfug.graphics import eqpage as P

DATA = pathlib.Path(__file__).parent / "data" / "eqpage"
CASES = sorted(p.stem for p in DATA.glob("*.json"))


def _case(name):
    d = json.loads((DATA / f"{name}.json").read_text())
    e = d["equation"]
    e["item"] = [[SimpleNamespace(**it) for it in part] for part in e["item"]]
    return SimpleNamespace(**e), d


def _same(a, b):
    if a[0] != b[0] or len(a) != len(b):
        return False
    for u, v in zip(a[1:], b[1:]):
        if isinstance(u, str) or isinstance(v, str):
            if u != v:
                return False
        elif abs(u - v) > 0.0101:        # the PDF is written with two decimals
            return False
    return True


@pytest.mark.parametrize("name", CASES)
def test_the_page_is_laid_out_as_fue_c(name):
    eq, d = _case(name)
    ops = P.layout_page(eq, [tuple(o) for o in d["outliers"]], True,
                        d["graph_height"])
    want = [tuple(o) for o in d["ops"]]
    assert len(ops) == len(want)
    wrong = [(i, a, b) for i, (a, b) in enumerate(zip(want, ops)) if not _same(a, b)]
    assert not wrong, wrong[:3]


def test_the_widths_are_those_of_the_standard_fonts():
    assert P.text_width("Helvetica", 10.0, "0.25") == pytest.approx(19.46)
    assert P.text_width("Times-Roman", 10.0, "Comments:") == pytest.approx(46.12)
    assert P.text_width("Symbol", 10.0, P.SYM_NABLA) == pytest.approx(7.13)


def test_a_long_first_line_breaks_after_a_sign():
    """RIPC.3.1 has twelve deterministic terms: they take two lines, and the
    second begins at the left margin."""
    eq, _ = _case("RIPC.3.1")
    ops, base, depth = P.layout_equation(eq, 500.0, P.MARGIN, P.PAGE_W - P.MARGIN)
    values = [o for o in ops if o[0] == "text" and o[3] == "Helvetica" and o[4] == P.SANS]
    assert len({round(o[2], 2) for o in values}) >= 4      # values and errors, twice
    assert max(o[1] for o in ops if o[0] == "text") < P.PAGE_W - P.MARGIN
    assert base < 500.0 and depth > 0.0


def test_the_outliers_are_the_residuals_at_three_deviations():
    res = [0.0, 0.5, -3.2, 0.1, 3.0, 2.99]
    out = P.outliers(res, 0.0, 1.0, lambda i: "d%d" % i)
    assert [(o, round(z, 2), d) for o, z, d in out] == [(3, -3.2, "d2"), (5, 3.0, "d4")]
    assert P.outliers(res, 0.0, 0.0) == []


def _residuals(n=120, freq=12, seed=3):
    rng = np.random.default_rng(seed)
    a = rng.normal(0.0, 0.004, n)
    a[40] = 0.02                                           # an outlier
    return Tseries(name="A", nobs=n, freq=freq, begyear=2001, begtime=3, data=a)


@pytest.mark.parametrize("fmt", ["pdf", "png", "svg"])
def test_the_page_is_drawn_in_the_three_formats(fmt):
    eq, _ = _case("DE.2")
    fig = P.plot_model_page(eq, _residuals(), lost=1, npar=3)
    w, h = fig.get_size_inches()
    assert (w * 72.0, h * 72.0) == pytest.approx((P.PAGE_W, P.PAGE_H))
    assert len(fig.axes) == 3                              # series, acf, pacf
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt)
    assert len(buf.getvalue()) > 5000


def test_the_graph_is_where_fue_c_puts_it():
    """Under the top margin, from the left margin, in its own size."""
    eq, _ = _case("DE.2")
    fig = P.plot_model_page(eq, _residuals(), lost=1)
    top = max(ax.get_position().y1 for ax in fig.axes) * P.PAGE_H
    left = min(ax.get_position().x0 for ax in fig.axes) * P.PAGE_W
    gtop = P.PAGE_H - P.MARGIN - P.GRAPH_TOP
    assert gtop - 252.0 < top < gtop
    assert P.MARGIN < left < P.MARGIN + 40.0


def test_the_table_dates_count_the_lost_observations():
    """The residuals begin after the observations lost to differencing."""
    eq, _ = _case("DE.2")
    seen = []
    orig = P.layout_page
    try:
        P.layout_page = lambda e, out, dates, gh: (seen.extend(out), orig(e, out, dates, gh))[1]
        P.plot_model_page(eq, _residuals(), lost=1)
    finally:
        P.layout_page = orig
    # residual 41 of a series that begins in 3/2001 and loses one: 8/2004
    assert [(o, d) for o, _, d in seen] == [(41, "8/2004")]


def test_text_is_fitted_to_the_width_it_was_measured_with():
    from matplotlib.figure import Figure
    fig = Figure(figsize=(P.PAGE_W / 72.0, P.PAGE_H / 72.0))
    P.draw_ops(fig, [("text", 100.0, 100.0, "Helvetica", 9.0, "0.0024", 0.0)])
    (patch,) = fig.artists
    box = patch.get_path().transformed(patch.get_transform()
                                       - fig.transFigure).get_extents()
    width = (box.x1 - box.x0) * P.PAGE_W
    assert width == pytest.approx(P.text_width("Helvetica", 9.0, "0.0024"), abs=1.0)
