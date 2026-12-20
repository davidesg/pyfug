"""BUG-0011: --format (y diffgraph(fmt=...)) elige el formato de las figuras."""
import matplotlib
matplotlib.use("Agg")
import numpy as np
import pytest

from pyfug import Tseries
from pyfug.graphics.engine import diffgraph


def _ser():
    return Tseries(name="X", nobs=48, freq=12, begyear=2000, begtime=1,
                   data=100 + np.arange(48) % 7.0)


@pytest.mark.parametrize("fmt", ["pdf", "png", "svg", "eps"])
def test_el_formato_pedido(tmp_path, fmt):
    r = diffgraph(_ser(), outname="X", case_a=True, case_c=True,
                  output_dir=str(tmp_path), fmt=fmt, case_ascii=False)
    figs = [f for f in r["files"] if not f.endswith(".out")]
    assert figs and all(f.endswith("." + fmt) for f in figs)


def test_un_formato_desconocido_es_un_error(tmp_path):
    with pytest.raises(ValueError, match="pdf, png, svg or eps"):
        diffgraph(_ser(), outname="X", case_a=True, output_dir=str(tmp_path),
                  fmt="jpg")


def test_la_orden_pasa_format(tmp_path, monkeypatch):
    import sys
    from pyfug import cli
    (tmp_path / "X.csv").write_text("v\n" + "\n".join(str(100 + i % 7) for i in range(48)))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["pyfug", "X.csv", "one", "-a", "-o", "o",
                                      "--format", "png"])
    cli.main()
    assert (tmp_path / "o" / "d0X_series.png").exists()
    assert not (tmp_path / "o" / "d0X_series.pdf").exists()
