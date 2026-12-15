---
id: BUG-0010
title: Los rótulos del eje de una serie anual van cada 20 años desde el primero, y fug C los pone en años redondos
status: fixed
severity: low
component: graphics
found_in: 2.1.0
fixed_in: sin publicar (tras 2.1.0)
reported: 2026-12-15
reporter: David / Claude — la página de un modelo anual junto a la de fue C
tags:
  - rotulos
  - frecuencia-anual
  - homologacion
references:
  - pyfug/graphics/fugplot.py — series_panel, annual_step, first_multiple
  - atsw-gui lib/fugplot/fugplot.c, plotsupport.c
  - bugs/BUG-0002 (el convenio anual anterior)
---

## Resumen

En una serie anual, `plot_combined` y `plot_series` ponían una línea y un
rótulo cada 20 años desde el primer año del eje (1766, 1786, 1806...). Era el
convenio de fug 1.12 con gnuplot, el que fijó BUG-0002. El fug C de atsw-gui
(`lib/fugplot`) lo cambió: rótulos en años redondos, cada 5 como GraphMaker o
cada 10, 20, 25, 50... si los de cuatro cifras no caben.

## Efecto

El gráfico de pyfug de una serie anual no era el de fug C: con 258 datos
desde 1766, pyfug rotulaba 1765, 1785... y fug C 1780, 1800... Se vio al
poner la página de un modelo dibujada por pyfug junto a la de fue C.

## Reproducción

`bugs/BUG-0010-repro/repro.py`.

## Causa

`series_panel` no llevaba `annual_step` ni `first_multiple` de
`plotsupport.c`.

## Arreglo

Portadas las dos funciones. El eje no cambia: sigue arrancando en
`begyear - outyear`, con el primer dato en el borde; lo que se redondea es
dónde van las líneas y los rótulos, y la primera línea sólo se traza pasado
el borde.

## Validación

`tests/test_bug_0002_frecuencia_anual.py`: los rótulos de tres series
anuales, el eje y el margen `outyear`.
