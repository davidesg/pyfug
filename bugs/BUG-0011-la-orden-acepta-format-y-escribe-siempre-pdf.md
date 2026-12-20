---
id: BUG-0011
title: La orden `pyfug` acepta `--format png` (o svg, eps) y escribe siempre PDF
status: fixed
severity: low
component: cli
found_in: 2.1.1
fixed_in: sin publicar (tras 2.1.1)
reported: 2026-12-19
reporter: la prueba de uso de atsw (art-python docs/ESTUDIO-prueba-de-uso.md §7, hallazgo 7)
tags:
  - cli
  - formato
references:
  - pyfug/cli.py (--format, que no se pasaba)
  - pyfug/graphics/engine.py diffgraph (las rutas en .pdf)
---

## Summary

`pyfug X.csv one -a --format png` escribe `d0X_series.pdf`. La opción se
lee y no se usa: `diffgraph` guardaba siempre en PDF.

## Impact

Quien pide un PNG (para una página web, un documento) recibe un PDF sin aviso.

## Reproduction

    python3 bugs/BUG-0011-repro/repro.py   # sale 1 mientras esté abierto

## Root cause

`cli.main` no pasaba `args.format` a `diffgraph` ni a `diffgraph_set`, y
`diffgraph` no tenía parámetro de formato: las cinco rutas acababan en `.pdf`.

## Fix

`diffgraph(..., fmt="pdf")` (pdf, png, svg o eps; otro valor es un error), y
la orden pasa `--format`. El PDF sigue siendo lo de siempre, como fug C.

## Validation

El repro sale 0; `tests/test_bug_0011_formato.py`.
