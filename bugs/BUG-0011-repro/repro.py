#!/usr/bin/env python3
"""BUG-0011: la orden pyfug acepta --format png y escribe un PDF.

La prueba de uso de atsw (art-python docs/ESTUDIO-prueba-de-uso.md §7,
hallazgo 7): `pyfug X.csv one -a --format png` deja `d0X_series.pdf`.
Sale con 1 mientras no escriba el PNG, con 0 cuando lo escriba.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
d = tempfile.mkdtemp()
with open(os.path.join(d, "X.csv"), "w") as fh:
    fh.write("v\n" + "\n".join(str(100 + i % 7) for i in range(48)) + "\n")
env = dict(os.environ, PYTHONPATH=os.path.abspath(ROOT), MPLBACKEND="Agg")
r = subprocess.run([sys.executable, "-m", "pyfug.cli", "X.csv", "one", "-a",
                    "-o", "o", "--format", "png"], cwd=d, env=env,
                   capture_output=True, text=True, stdin=subprocess.DEVNULL)
got = sorted(os.listdir(os.path.join(d, "o"))) if os.path.isdir(os.path.join(d, "o")) else []
print(f"--format png escribe: {got}")
if r.returncode != 0:
    print(r.stderr[-1500:])
    sys.exit(2)
sys.exit(0 if "d0X_series.png" in got and "d0X_series.pdf" not in got else 1)
