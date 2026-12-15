# The page of a model, as fue C draws it

Eleven runs of the battery of fue C (atsw-gui, `engines/fue/tests`). Each
file has the equation of the run (as `fue.equation.build` gives it, with the
estimates of the `.out`), the outliers of its table, the height of its graph
and `ops`: what fue C writes in the page of its PDF after the graph, each
text and each line with its place in points, read from the PDF itself.

`tests/test_eqpage.py` lays the page out from the equation and requires the
same list, to the hundredth of a point the PDF is written with.
