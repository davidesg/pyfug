"""The page of an estimated model: the graph of the residuals, the equation
and the table of the outliers.

Port of fug C: atsw-gui `lib/equation/eqdraw.c`. The page is the one that
pdflatex makes of fue's LaTeX file, measured on it: where TeX puts each atom,
how far apart the lines are, where a line breaks, where the table goes. The
numbers below are TeX's, in points at the size of the equation.

The page is LAID OUT with the widths of the standard PDF fonts, as the C
program does (`_fd_metrics`), and gives a list of what to draw and where
(`layout_equation`, `layout_page`): that list is the one fue C writes in its
PDF. It is DRAWN with matplotlib (`plot_model_page`), each text fitted to the
width it was measured with, so the page is the same in PDF, PNG and SVG and
with whatever fonts the machine has.

The equation is the one `fue.equation.build` gives: any object with its
fields does.
"""

from __future__ import annotations

import copy
import math

from pyfug.graphics._fd_metrics import WIDTHS

# The vocabulary of the equation (atsw-gui lib/equation/equation.h)
CS_OMEGA, CS_DELTA, CS_PHI, CS_PHIF, CS_MU = range(5)
(EI_TEXT, EI_COEF, EI_B, EI_NABLA, EI_HARMONIC, EI_DUMMY, EI_ALTER,
 EI_OPEN, EI_CLOSE, EI_OP, EI_INPUT) = range(11)
(EQ_DETER, EQ_ARR, EQ_ARA, EQ_ARF, EQ_MAR, EQ_MAA, EQ_MAF,
 EQ_MU, EQ_NRDIFF, EQ_NADIFF, EQ_IFADF, EQ_TRANS) = range(12)

# ── TeX's measures, in points at 10pt ─────────────────────────────────────
SIZE = 10.0            # \footnotesize of a 12pt article
SANS = 9.0             # Helvetica at 9pt has the widths of cmss10
SCRIPT = 7.0           # \scriptsize of the subscripts and fractions
SCRIPT_SANS = 6.3

THIN, MED, THICK = 3.0 / 18.0 * SIZE, 4.0 / 18.0 * SIZE, 5.0 / 18.0 * SIZE
QUAD = SIZE

BSKIP = 19.2           # \baselineskip: 12pt x \linespread{1.6}
LSKIP = 1.0            # \lineskip
STRUT_H = 13.44        # the strut of an array: 0.7 \baselineskip
STRUT_D = 5.76         #                        0.3 \baselineskip
SE_DROP = 9.8          # from the value to its standard error
EST_TRIM = 9.0         # \hspace{-.125in}
EST_SEP = 5.0          # \arraycolsep

AXIS = 2.5             # the math axis
RULE = 0.4             # the rule of a fraction
NULLDELIM = 1.2        # \nulldelimiterspace
NUM_UP, DEN_DOWN = 3.94, 3.44   # numerator and denominator of a text fraction
SUP_UP = 3.63          # superscript
SUB_DOWN, SUB2_DOWN = 1.5, 2.47  # subscript alone, and with a superscript
LIMIT_DOWN = 6.17      # the label of \underset, under the box
SLANT = 0.21           # the Greek letters: math italic

# The advance of the Computer Modern glyph that each one takes the place of
CM_OP, CM_PAREN, CM_SLASH, CM_SEMI, CM_COMMA, CM_PCT = 7.78, 3.89, 5.0, 2.78, 2.78, 8.33
CM_B, CM_T, CM_F, CM_I = 7.59, 3.61, 4.90, 4.40
CM_NABLA, CM_PI, CM_SIGMA, CM_XI = 8.33, 5.70, 5.71, 4.38
CM_DELIM = 6.65        # \left[ and \right] of cmex

# The page (geometry: margin=2.5cm, landscape)
PAGE_W, PAGE_H = 841.89, 595.276     # A4, landscape
MARGIN = 70.866
GRAPH_TOP = 12.7       # the graph, under the top margin
TABLE_GAP = 29.3       # \bigskip, multicols: from the equation
ROW = 19.6             # the first row of the tabular, under \hline
ROW_NEXT = 10.56       # the next ones: \vspace{-.12in} after each row
TABCOLSEP = 6.0
COLSEP = 10.0          # \columnsep of multicols

F_SANS, F_ROMAN, F_ITALIC, F_GREEK = "Helvetica", "Times-Roman", "Times-Italic", "Symbol"

# In Symbol's own encoding
SYM_PI, SYM_SIGMA, SYM_XI, SYM_MINUS, SYM_NABLA, SYM_RADICAL = (
    "p", "s", "x", "-", "\xd1", "\xd6")
_SYMBOL_UNICODE = {"p": "π", "s": "σ", "x": "ξ", "-": "−",
                   "\xd1": "∇", "\xd6": "√"}


def text_width(font, size, s):
    """The width of a text in a standard font (fd_text_width)."""
    w = WIDTHS[font]
    return sum(w[ord(c)] if ord(c) < 256 else 0 for c in s) * size / 1000.0


def decimals(it):
    """The decimals a coefficient is written with (eq_decimals)."""
    v = it.value
    if it.style in (CS_PHI, CS_PHIF):
        return 2
    if it.style == CS_DELTA:
        return 2 if v >= .10 else 3 if v >= .01 else 4
    if v >= .10:
        return 2
    if v >= .01:
        return 3
    if v >= .001:
        return 4
    if v >= .0001:
        return 5
    return 6


# ── The pen: TeX's atoms, from left to right ──────────────────────────────

A_NONE, A_ORD, A_OP, A_BIN, A_REL, A_OPEN, A_CLOSE, A_PUNCT, A_INNER = range(9)
MAXLINES = 64

# TeX's spacing between two atoms, text style: 0, 1 thin, 2 med, 3 thick
_TEX_SPACE = (
    # none ord op bin rel open close punct inner
    (0, 0, 0, 0, 0, 0, 0, 0, 0),    # none
    (0, 0, 1, 2, 3, 0, 0, 0, 1),    # ord
    (0, 1, 1, 0, 3, 0, 0, 0, 1),    # op
    (0, 2, 2, 0, 0, 2, 0, 0, 2),    # bin
    (0, 3, 3, 0, 0, 3, 0, 0, 3),    # rel
    (0, 0, 0, 0, 0, 0, 0, 0, 0),    # open
    (0, 0, 1, 2, 3, 0, 0, 0, 1),    # close
    (0, 1, 1, 0, 1, 1, 1, 1, 1),    # punct
    (0, 1, 1, 2, 3, 1, 0, 1, 1),    # inner
)
_AMOUNT = (0.0, THIN, MED, THICK)


class _Pen:
    def __init__(self, ops, left, right):
        self.f = ops               # the list of what is drawn; None: only measure
        self.x, self.y = left, 0.0  # y: the baseline of this line
        self.left, self.right = left, right
        self.last = A_NONE         # the atom before
        self.line, self.wrap = 0, True
        self.h = [0.0] * MAXLINES
        self.d = [0.0] * MAXLINES
        self.base = [0.0] * MAXLINES
        self.drawing = False       # the second pass: base[] is known
        self.lw = None

    def copy(self):
        q = copy.copy(self)
        q.h, q.d = list(self.h), list(self.d)
        return q

    # what is drawn
    def text(self, x, y, font, size, s, slant=0.0):
        if self.f is not None:
            self.f.append(("text", x, y, font, size, s, slant))

    def rule(self, x1, y1, x2, y2):
        if self.f is not None:
            self.f.append(("line", x1, y1, x2, y2, RULE))


def _atom(p, kind):
    """The next atom: the space TeX puts before it. Returns the kind it took
    (a binary operator where it cannot be one is an ordinary atom)."""
    if kind == A_BIN and p.last in (A_NONE, A_BIN, A_OP, A_REL, A_OPEN, A_PUNCT):
        kind = A_ORD
    p.x += _AMOUNT[_TEX_SPACE[p.last][kind]]
    p.last = kind
    return kind


def _grow(p, h, d):
    if h > p.h[p.line]:
        p.h[p.line] = h
    if d > p.d[p.line]:
        p.d[p.line] = d


def _newline(p):
    if p.line < MAXLINES - 1:
        p.line += 1
    p.x = p.left
    p.last = A_NONE
    if p.drawing:
        p.y = p.base[p.line]


def _glyph(p, font, size, rise, s, cm):
    """Text in a font, in the advance cm of the glyph of Computer Modern that
    it replaces (centred in it), or in its own width when cm is 0."""
    w = text_width(font, size, s)
    adv = cm if cm > 0.0 else w
    p.text(p.x + (adv - w) / 2.0, p.y + rise, font, size, s)
    p.x += adv


def _italic(p, size, rise, s):
    """An italic letter. Times Italic is narrower than the math italic of
    Computer Modern: in its advance it would leave a gap before a ")", so it
    keeps its own width and the italic correction of TeX (0.05em)."""
    p.text(p.x, p.y + rise, F_ITALIC, size, s)
    p.x += text_width(F_ITALIC, size, s) + 0.05 * size


def _greek(p, size, rise, s, cm):
    """A Greek letter, slanted."""
    w = text_width(F_GREEK, size, s)
    adv = cm if cm > w else w
    p.text(p.x + (adv - w) / 2.0 - SLANT * rise, p.y + rise, F_GREEK, size, s, SLANT)
    p.x += adv


def _sans(p, size, rise, s):
    _glyph(p, F_SANS, size, rise, s, 0.0)


def _sans_width(size, s):
    return text_width(F_SANS, size, s)


def _op_glyph(p, op):
    """The binary operators and the relation."""
    if op == "-":
        _glyph(p, F_GREEK, SIZE, 0.0, SYM_MINUS, CM_OP)
    elif op == "+":
        _glyph(p, F_ROMAN, SIZE, 0.0, "+", CM_OP)
    else:
        _glyph(p, F_ROMAN, SIZE, 0.0, "=", CM_OP)
    _grow(p, 5.8, 0.8)


def _paren(p, s):
    _glyph(p, F_ROMAN, SIZE, 0.0, s, CM_PAREN)
    _grow(p, 7.5, 2.5)


def _scripts(p, sub, sup):
    """A subscript and a superscript after what was just written (both sans
    serif, as \\mathsf{N_t} and B^{\\mathsf{2}})."""
    x0, ws, wp = p.x, 0.0, 0.0
    if sub is not None:
        down = SUB2_DOWN if sup is not None else SUB_DOWN
        ws = _sans_width(SCRIPT_SANS, sub)
        p.text(x0, p.y - down, F_SANS, SCRIPT_SANS, sub)
        _grow(p, 0.0, down + 0.3)
    if sup is not None:
        wp = _sans_width(SCRIPT_SANS, sup)
        p.text(x0, p.y + SUP_UP, F_SANS, SCRIPT_SANS, sup)
        _grow(p, SUP_UP + 4.9, 0.0)
    p.x = x0 + max(ws, wp) + 0.5              # \scriptspace


def _name_t(p, name):
    """A name with its subscript t: \\mathsf{X_{t}}."""
    _atom(p, A_ORD)
    _sans(p, SANS, 0.0, name)
    _grow(p, 6.94, 0.0)
    _scripts(p, "t", None)


def _measure(p, draw):
    """Measure what draw() would take, on the line where the pen is, without
    breaking it: the advance, and how high and deep it goes."""
    m = p.copy()
    m.f = None
    m.drawing = False
    m.wrap = False
    m.x = 0.0
    m.line = MAXLINES - 1
    m.h[m.line] = m.d[m.line] = 0.0
    draw(m)
    return m.x, m.h[m.line], m.d[m.line]


def _fit(p, draw):
    """TeX breaks a formula after a binary operator or a relation: what
    follows goes to the next line if it does not fit in this one."""
    if not p.wrap or p.x <= p.left:
        return
    w, _, _ = _measure(p, draw)
    if p.x + w > p.right:
        _newline(p)


# ── The coefficients: \est{value}{(error)} ────────────────────────────────

def _se_draw(p, it, dec, x, y):
    """The standard error in parentheses. eqlatex.c put them inside \\mathsf
    with the omegas of 4 decimals and outside in all the others: so they are,
    sans serif or roman, each in the advance of the parenthesis of cmss or
    cmr (the same: 0.389em)."""
    font = F_SANS if (it.style == CS_OMEGA and dec == 4) else F_ROMAN
    size = SANS if font == F_SANS else SIZE
    num = "%.*f" % (dec, it.se)
    p.text(x + (CM_PAREN - text_width(font, size, "(")) / 2.0, y, font, size, "(")
    x += CM_PAREN
    p.text(x, y, F_SANS, SANS, num)
    x += _sans_width(SANS, num)
    p.text(x + (CM_PAREN - text_width(font, size, ")")) / 2.0, y, font, size, ")")


def _coef_box(p, it):
    dec = decimals(it)
    val = "%.*f" % (dec, it.value)
    wv = _sans_width(SANS, val)
    _atom(p, A_ORD)
    if not it.has_se:
        _sans(p, SANS, 0.0, val)
        _grow(p, 6.94, 0.0)
        return
    ws = _sans_width(SANS, "%.*f" % (dec, it.se)) + 2.0 * CM_PAREN
    wide = max(wv, ws)
    x0 = p.x + EST_SEP - EST_TRIM
    p.text(x0 + (wide - wv) / 2.0, p.y, F_SANS, SANS, val)
    _se_draw(p, it, dec, x0 + (wide - ws) / 2.0, p.y - SE_DROP)
    p.x += wide - 2.0 * EST_TRIM + 2.0 * EST_SEP
    _grow(p, STRUT_H, SE_DROP + STRUT_D)


def _coef(p, it):
    """A coefficient with the sign before it: the sign is a binary operator."""
    if it.value == 0.0 and it.sign != " " and not it.has_se:
        return
    if it.sign != " ":
        _atom(p, A_BIN)
        _op_glyph(p, it.sign)
    _coef_box(p, it)


def _bee(p, it):
    """B or B^k, in math italic."""
    _atom(p, A_ORD)
    _italic(p, SIZE, 0.0, "B")
    _grow(p, 6.83, 0.0)
    if it.a != 1 or it.b:
        _scripts(p, None, "%d" % it.a)


# ── The variables ─────────────────────────────────────────────────────────

def _fraction(p, mult, den):
    """\\frac{num}{den} of a harmonic: an ordinary atom in amsmath."""
    _atom(p, A_ORD)
    n, d = "%d" % mult, "%d" % den
    wn = (0.0 if mult == 1 else _sans_width(SCRIPT_SANS, n)) + CM_PI * SCRIPT / SIZE
    wd = _sans_width(SCRIPT_SANS, d)
    w = max(wn, wd)
    x0 = p.x + NULLDELIM
    cx = x0 + w / 2.0
    q = p.copy()
    q.x = cx - wn / 2.0
    q.y = p.y + NUM_UP
    if mult != 1:
        _sans(q, SCRIPT_SANS, 0.0, n)
    _greek(q, SCRIPT, 0.0, SYM_PI, CM_PI * SCRIPT / SIZE)
    p.text(cx - wd / 2.0, p.y - DEN_DOWN, F_SANS, SCRIPT_SANS, d)
    p.rule(x0, p.y + AXIS, x0 + w, p.y + AXIS)
    p.x = x0 + w + NULLDELIM
    _grow(p, NUM_UP + 4.9, DEN_DOWN + 0.2)


def _harmonic(p, it):
    """cos and sin of a multiple of pi, in t."""
    c = it.text[:1] == "c"
    _atom(p, A_OP)
    _glyph(p, F_ROMAN, SIZE, 0.0, "cos" if c else "sin", 13.38 if c else 12.28)
    _grow(p, 6.94, 0.0)
    _fraction(p, it.a, it.b)
    _atom(p, A_ORD)
    _italic(p, SIZE, 0.0, "t")


def _xi(p, kind, date):
    """xi_t^{sup} of an intervention: the kind in math italic, the date sans."""
    _atom(p, A_ORD)
    _greek(p, SIZE, 0.0, SYM_XI, CM_XI)
    _grow(p, 6.94, 1.94)
    x0 = p.x
    ws = CM_T * SCRIPT / SIZE
    wp = 0.0
    both = kind is not None or date is not None
    p.text(x0, p.y - (SUB2_DOWN if both else SUB_DOWN), F_ITALIC, SCRIPT, "t")
    if both:
        q = p.copy()
        q.x = x0 + SLANT * SUP_UP + 0.3          # the italic correction
        q.y = p.y + SUP_UP
        if kind is not None:
            _italic(q, SCRIPT, 0.0, kind)
            _glyph(q, F_ROMAN, SCRIPT, 0.0, ",", CM_COMMA * SCRIPT / SIZE)
        if date is not None:
            _sans(q, SCRIPT_SANS, 0.0, date)
        wp = q.x - x0
        _grow(p, SUP_UP + 4.9, 0.0)
    _grow(p, 0.0, SUB2_DOWN + 0.3)
    p.x = x0 + max(ws, wp) + 0.5


def _dummy(p, it):
    if it.text == "season":
        _xi(p, None, "%d" % it.a)
    elif it.text == "":                          # non-standard
        _xi(p, None, None)
    elif it.b == 0:                              # easter, trend: its name
        _atom(p, A_ORD)
        _glyph(p, F_ROMAN, SIZE, 0.0, it.text, 0.0)
        _grow(p, 6.94, 0.0)
    else:
        _xi(p, it.text, "%d" % it.b if it.a == 0 else "%d/%d" % (it.a, it.b))


def _alternating(p):
    """(-1)^t"""
    _atom(p, A_OPEN)
    _paren(p, "(")
    _atom(p, A_BIN)                              # an ordinary one
    _op_glyph(p, "-")
    _atom(p, A_ORD)
    _sans(p, SANS, 0.0, "1")
    _atom(p, A_CLOSE)
    _paren(p, ")")
    p.text(p.x, p.y + SUP_UP, F_ITALIC, SCRIPT, "t")
    p.x += CM_T * SCRIPT / SIZE + 0.5
    _grow(p, SUP_UP + 4.9, 2.5)


def _series(p, name, log, boxcox, lam):
    """ln X_t, X_t or X_t^{(lambda)}: the output, or an input of a transfer."""
    if log:
        _atom(p, A_OP)
        _glyph(p, F_ROMAN, SIZE, 0.0, "ln", 8.34)
        _grow(p, 6.94, 0.0)
    if boxcox and not log:
        _atom(p, A_ORD)
        _sans(p, SANS, 0.0, name)
        _grow(p, 6.94, 0.0)
        _scripts(p, "t", "(%.2f)" % lam)
        return
    _name_t(p, name)


# ── The parts ─────────────────────────────────────────────────────────────

def _draw_items(p, items, part):
    for it in items:
        k = it.kind
        if k == EI_OPEN:
            _atom(p, A_OPEN)
            _paren(p, "(")
        elif k == EI_CLOSE:
            _atom(p, A_CLOSE)
            _paren(p, ")")
        elif k == EI_TEXT:
            if it.text == "1":
                _atom(p, A_ORD)
                # the annual AR factors wrote the 1 without \mathsf
                if part == EQ_ARA:
                    _glyph(p, F_ROMAN, SIZE, 0.0, "1", 5.0)
                else:
                    _sans(p, SANS, 0.0, "1")
                _grow(p, 6.94, 0.0)
            elif it.text == "t":
                _atom(p, A_ORD)
                _italic(p, SIZE, 0.0, "t")
            elif it.text == "N":
                _name_t(p, "N")
        elif k == EI_COEF:
            _coef(p, it)
        elif k == EI_B:
            _bee(p, it)
        elif k == EI_HARMONIC:
            _harmonic(p, it)
        elif k == EI_DUMMY:
            _dummy(p, it)
        elif k == EI_ALTER:
            _alternating(p)
        elif k == EI_INPUT:
            if it.a in (3, 4):                   # w_{B,t}, A_{B,t}: a VARMA
                _atom(p, A_ORD)
                _sans(p, SANS, 0.0, "w" if it.a == 3 else "A")
                _grow(p, 6.94, 0.0)
                _scripts(p, "%s,t" % it.text, None)
            elif it.a == 5:                      # ec_{t-1}: a VEC
                _atom(p, A_ORD)
                _sans(p, SANS, 0.0, "ec")
                _grow(p, 6.94, 0.0)
                _scripts(p, it.text, None)
            else:
                _series(p, it.text, it.a == 1, it.a == 2, it.value)
        elif k == EI_OP:
            if it.sign == "/":                   # \, / ( 1 - ... )
                p.x += THIN
                _atom(p, A_ORD)
                _glyph(p, F_ROMAN, SIZE, 0.0, "/", CM_SLASH)
                _grow(p, 7.5, 2.5)
            else:
                _atom(p, A_BIN)
                _op_glyph(p, it.sign)


def _term_start(it):
    return it.kind == EI_OP and it.sign in ("+", "-")


def _terms(p, items, part, start_at):
    """The terms of the first line (EQ_TRANS, EQ_DETER): each one begins with
    its sign, and the line breaks after the sign when the term does not fit."""
    i, n = start_at, len(items)
    while i < n:
        start = i
        if _term_start(items[i]):
            # fue wrote nothing when the first omega was exactly zero
            if not items[i].a:
                _atom(p, A_BIN)
                _op_glyph(p, items[i].sign)
            i += 1
            start = i
        while i < n and not _term_start(items[i]):
            i += 1
        body = items[start:i]
        _fit(p, lambda m: _draw_items(m, body, part))
        _draw_items(p, body, part)


def _factor(p, items, part):
    """A factor: (1 - phi B - ...); the line can break after each sign."""
    i, n = 0, len(items)
    while i < n:
        it = items[i]
        if it.kind == EI_COEF and it.sign != " ":
            null = it.value == 0.0 and not it.has_se
            if not null:
                _atom(p, A_BIN)
                _op_glyph(p, it.sign)
            start = i
            i += 1
            while i < n and items[i].kind != EI_COEF:
                i += 1
            # the body without its sign, to measure where it would go
            body = [copy.copy(items[start])] + list(items[start + 1:i])
            body[0].sign = " "
            if not null:
                _fit(p, lambda m: _draw_items(m, body, part))
            _draw_items(p, body, part)
        else:
            _draw_items(p, [it], part)
            i += 1


def _label_under(p, x0, x1, depth, f):
    num = "%d" % f
    w = CM_F * SCRIPT / SIZE + CM_OP * SCRIPT / SIZE + _sans_width(SCRIPT_SANS, num)
    x = (x0 + x1) / 2.0 - w / 2.0
    y = p.y - depth - LIMIT_DOWN
    p.text(x, y, F_ITALIC, SCRIPT, "f")
    x += CM_F * SCRIPT / SIZE
    p.text(x + (CM_OP - text_width(F_ROMAN, SIZE, "=")) * SCRIPT / SIZE / 2.0,
           y, F_ROMAN, SCRIPT, "=")
    x += CM_OP * SCRIPT / SIZE
    p.text(x, y, F_SANS, SCRIPT_SANS, num)
    _grow(p, 0.0, depth + LIMIT_DOWN + 1.0)


def _fixed_factor(p, items, part, f):
    """\\underset{f = k}{ ... }: an operator atom with its label under it."""
    _atom(p, A_OP)
    _, _, d = _measure(p, lambda m: _factor(m, items, part))
    x0 = p.x
    save = p.last
    p.last = A_NONE
    _factor(p, items, part)
    p.last = save
    _label_under(p, x0, p.x, d, f)


def _nabla(p):
    _atom(p, A_ORD)
    _glyph(p, F_GREEK, SIZE, 0.0, SYM_NABLA, CM_NABLA)
    _grow(p, 6.83, 0.0)


def _ifadf_factor(p, i, freq):
    """An individual factor of the annual difference: (1 - sqrt3 B + B^2)."""
    if i == 0:
        _nabla(p)
        return
    _atom(p, A_OP)
    x0 = p.x
    save = p.last
    p.last = A_NONE
    _atom(p, A_OPEN)
    _paren(p, "(")
    _atom(p, A_ORD)
    _sans(p, SANS, 0.0, "1")
    if freq == 4 or i == 6 or i == 3:
        _atom(p, A_BIN)
        _op_glyph(p, "+")
        _atom(p, A_ORD)
        _italic(p, SIZE, 0.0, "B")
        if (freq == 4 and i == 1) or (freq != 4 and i == 3):
            _scripts(p, None, "2")
    else:
        _atom(p, A_BIN)
        _op_glyph(p, "-" if i < 3 else "+")
        if i in (1, 5):                          # sqrt 3
            w = _sans_width(SANS, "3")
            _atom(p, A_ORD)
            _glyph(p, F_GREEK, SIZE, 0.0, SYM_RADICAL, 0.0)
            p.rule(p.x, p.y + 7.6, p.x + w, p.y + 7.6)
            _sans(p, SANS, 0.0, "3")
            _grow(p, 8.2, 1.0)
        else:
            _atom(p, A_ORD)
        _italic(p, SIZE, 0.0, "B")
        _atom(p, A_BIN)
        _op_glyph(p, "+")
        _atom(p, A_ORD)
        _italic(p, SIZE, 0.0, "B")
        _scripts(p, None, "2")
    _atom(p, A_CLOSE)
    _paren(p, ")")
    p.last = save
    _label_under(p, x0, p.x, 2.5, i)


def _split_factors(items):
    """The factors of a part: each one from its opening to the next."""
    out, i, n = [], 0, len(items)
    while i < n:
        start = i
        i += 1
        while i < n and items[i].kind != EI_OPEN:
            i += 1
        out.append(items[start:i])
    return out


def _one_factor(p, items, part):
    if items[0].kind == EI_OPEN and items[0].bracket == "f":
        _fixed_factor(p, items, part, items[0].a)
    else:
        _factor(p, items, part)


def _factors(p, eq, part):
    if not eq.used[part]:
        return
    for items in _split_factors(eq.item[part]):
        _one_factor(p, items, part)


# ── The equation ──────────────────────────────────────────────────────────

def _differences(p, eq):
    """[ nabla ... N_t - mu ]: inside \\left[ and \\right], or alone without mu."""
    noise = eq.used[EQ_DETER] or eq.used[EQ_TRANS]
    if eq.used[EQ_NRDIFF]:
        _nabla(p)
        if eq.item[EQ_NRDIFF][0].a > 1:
            _scripts(p, None, "%d" % eq.item[EQ_NRDIFF][0].a)
    if eq.used[EQ_NADIFF]:
        _nabla(p)
        _scripts(p, "%d" % eq.item[EQ_NADIFF][0].b, None)
    if eq.used[EQ_IFADF]:
        for it in eq.item[EQ_IFADF]:
            _ifadf_factor(p, 0 if it.kind == EI_NABLA else it.a, eq.freq)
    if noise:
        _name_t(p, "N")
    else:
        _series(p, eq.name, eq.is_log, getattr(eq, "boxcox", False),
                getattr(eq, "lam", 0.0))
    if eq.used[EQ_MU]:
        _coef(p, eq.item[EQ_MU][0])


def _bracket_group(p, eq):
    """\\left[ ... \\right]: the delimiters grow with what they hold."""
    _atom(p, A_INNER)
    _, h, d = _measure(p, lambda m: _differences(m, eq))
    m = max(h - AXIS, d + AXIS)
    T = max(2.0 * m * 0.901, 2.0 * m - 5.0)
    T = 6.0 * math.ceil(T / 6.0)                 # the pieces of cmex
    top, bot = AXIS + T / 2.0, AXIS - T / 2.0

    x = p.x
    p.rule(x + 5.5, p.y + top, x + 2.4, p.y + top)
    p.rule(x + 2.4, p.y + top, x + 2.4, p.y + bot)
    p.rule(x + 2.4, p.y + bot, x + 5.5, p.y + bot)
    p.x += CM_DELIM
    save = p.last
    p.last = A_NONE
    _differences(p, eq)
    p.last = save
    x = p.x
    p.rule(x + 1.15, p.y + top, x + 4.25, p.y + top)
    p.rule(x + 4.25, p.y + top, x + 4.25, p.y + bot)
    p.rule(x + 4.25, p.y + bot, x + 1.15, p.y + bot)
    p.x += CM_DELIM
    _grow(p, top, -bot)


def _noise_left(p, eq):
    if eq.used[EQ_MU]:
        _bracket_group(p, eq)
    else:
        _differences(p, eq)


def _sigma_hat(p, sub):
    """sigma-hat with its subscript."""
    _atom(p, A_ORD)
    x0 = p.x
    _greek(p, SIZE, 0.0, SYM_SIGMA, CM_SIGMA)
    cx, top = x0 + CM_SIGMA / 2.0 + SLANT * 4.3 + 0.3, p.y + 5.4
    p.rule(cx - 1.7, top, cx, top + 1.5)
    p.rule(cx, top + 1.5, cx + 1.7, top)
    _grow(p, 7.2, 0.0)
    _scripts(p, sub, None)


def _tail_sigma(p, eq):
    _sigma_hat(p, eq.residuals)
    _atom(p, A_REL)
    _op_glyph(p, "=")
    _atom(p, A_ORD)
    if eq.sigma_pct:
        _sans(p, SANS, 0.0, "%.2f" % eq.sigma)
        _glyph(p, F_ROMAN, SIZE, 0.0, "%", CM_PCT)
    else:
        _sans(p, SANS, 0.0, "%.4g" % eq.sigma)
    _grow(p, 7.5, 0.8)


def _ma_first(p, eq):
    """The first part of the MA side, to know if the line breaks after "="."""
    for part in (EQ_MAR, EQ_MAA, EQ_MAF):
        if eq.used[part] and eq.item[part]:
            _one_factor(p, _split_factors(eq.item[part])[0], part)
            return
    _name_t(p, eq.residuals)


def _draw_all(p, eq):
    # ln Y_t = transfers + deterministic terms + N_t
    if eq.used[EQ_TRANS] or eq.used[EQ_DETER]:
        _series(p, eq.name, eq.is_log, getattr(eq, "boxcox", False),
                getattr(eq, "lam", 0.0))
        _atom(p, A_REL)
        _op_glyph(p, "=")
        if eq.used[EQ_TRANS]:
            _terms(p, eq.item[EQ_TRANS], EQ_TRANS, 0)
        if eq.used[EQ_DETER]:
            _terms(p, eq.item[EQ_DETER], EQ_DETER, 2)
        else:
            _atom(p, A_BIN)
            _op_glyph(p, "+")
            _fit(p, lambda m: _name_t(m, "N"))
            _name_t(p, "N")
        _newline(p)                              # \\

    # phi(B) [ nabla N_t - mu ] = theta(B) A_t ;  sigma
    _factors(p, eq, EQ_ARR)
    _factors(p, eq, EQ_ARA)
    _factors(p, eq, EQ_ARF)
    _fit(p, lambda m: _noise_left(m, eq))
    _noise_left(p, eq)
    _atom(p, A_REL)
    _op_glyph(p, "=")
    cruz_ar = getattr(eq, "cruz_ar", None)
    if cruz_ar:                         # a VARMA: the AR cross terms first
        _terms(p, cruz_ar, EQ_TRANS, 0)
        _atom(p, A_BIN)
        _op_glyph(p, "+")
    _fit(p, lambda m: _ma_first(m, eq))
    _factors(p, eq, EQ_MAR)
    _factors(p, eq, EQ_MAA)
    _factors(p, eq, EQ_MAF)
    _name_t(p, eq.residuals)
    cruz_ma = getattr(eq, "cruz_ma", None)
    if cruz_ma:                         # and the MA ones after A_t
        _terms(p, cruz_ma, EQ_TRANS, 0)
    _atom(p, A_PUNCT)
    _glyph(p, F_ROMAN, SIZE, 0.0, ";", CM_SEMI)
    p.x += QUAD            # \quad; the thin space after ; comes with sigma
    if p.wrap:
        w, _, _ = _measure(p, lambda m: _tail_sigma(m, eq))
        if p.x + w > p.right:
            _newline(p)
    _tail_sigma(p, eq)
    for line in (getattr(eq, "nota", "") or "").split("\n"):
        if line:                        # lines under it: what w_{B,t} is
            _newline(p)
            _atom(p, A_ORD)
            _sans(p, SANS, 0.0, line)
            _grow(p, 6.94, 2.0)


def layout_equation(eq, top, left, right):
    """The equation, typeset from `top` down between `left` and `right`
    (eq_draw). Returns (ops, base, depth): what to draw, the baseline of the
    last line and how deep that line goes. Each op is
    ("text", x, y, font, size, text, slant) or ("line", x1, y1, x2, y2, width),
    in points from the bottom-left corner."""
    # the first pass: how high and deep each line is
    p = _Pen(None, left, right)
    _draw_all(p, eq)
    n = p.line + 1

    # the baselines, as TeX sets them
    base, y = [0.0] * MAXLINES, top
    for i in range(n):
        prev = 0.0 if i == 0 else p.d[i - 1]
        y -= BSKIP if BSKIP - prev - p.h[i] >= 0.0 else prev + LSKIP + p.h[i]
        base[i] = y
    depth = p.d[n - 1]

    # the second pass, drawing
    ops = []
    q = _Pen(ops, left, right)
    q.base = base
    q.y = base[0]
    q.drawing = True
    _draw_all(q, eq)
    return ops, base[n - 1], depth


# ── The table of the outliers: the tabular of _res.tex ────────────────────

def outliers(res, mean, sd, date=None):
    """The residuals at three standard deviations or more (eq_outliers), as
    (observation, standardized value, date). date(i): the date of the i-th
    residual (from 0), or None for a table without dates."""
    out = []
    for i, r in enumerate(res):
        z = (r - mean) / sd if sd > 0.0 else 0.0
        if abs(z) < 3.0:
            continue
        out.append((i + 1, z, date(i) if date is not None else ""))
    return out


def _layout_table(ops, out, dates, left, base, comments_x):
    def rw(s):
        return text_width(F_ROMAN, SIZE, s)

    def centred(xc, y, s):
        ops.append(("text", xc - rw(s) / 2.0, y, F_ROMAN, SIZE, s, 0.0))

    def rule(x1, y1, x2, y2):
        ops.append(("line", x1, y1, x2, y2, RULE))

    head = ["Obs.", "Date", "Std. Val."]
    # the width of each column: the widest of its cells
    w = [rw(h) for h in head]
    for obs, z, d in out:
        w[0] = max(w[0], rw("%d" % obs))
        w[1] = max(w[1], rw(d))
        w[2] = max(w[2], rw("%.2f" % z))
    if not dates:
        w[1], head[1] = w[2], head[2]
    ncol = 3 if dates else 2
    x = [left + TABCOLSEP]
    for c in range(1, ncol):
        x.append(x[c - 1] + w[c - 1] + 2.0 * TABCOLSEP)
    right = x[ncol - 1] + w[ncol - 1] + TABCOLSEP

    rule(left, base + STRUT_H + RULE / 2.0, right, base + STRUT_H + RULE / 2.0)
    for c in range(ncol):
        centred(x[c] + w[c] / 2.0, base, head[c])
    rule(left, base - STRUT_D - RULE / 2.0, right, base - STRUT_D - RULE / 2.0)

    y = base
    for k, (obs, z, d) in enumerate(out):
        y -= ROW if k == 0 else ROW_NEXT
        centred(x[0] + w[0] / 2.0, y, "%d" % obs)
        if dates:
            centred(x[1] + w[1] / 2.0, y, d)
            centred(x[2] + w[2] / 2.0, y, "%.2f" % z)
        else:
            centred(x[1] + w[1] / 2.0, y, "%.2f" % z)

    # \underline{\textbf{Comments:}}, in the second column. fug C has no bold
    # roman among its fonts and overprints it: so it is here.
    y = base + 1.8
    for c in range(3):
        ops.append(("text", comments_x + 0.22 * c, y, F_ROMAN, SIZE, "Comments:", 0.0))
    rule(comments_x, y - 2.3, comments_x + rw("Comments:") + 0.44, y - 2.3)


def layout_page(eq, out=(), dates=True, graph_height=0.0):
    """The page without its graph (eq_page_pdf): the equation under a graph
    of `graph_height` points (already scaled) and the table of the outliers
    under the equation. Returns the list of what to draw, in points from the
    bottom-left corner of an A4 landscape page."""
    gtop = PAGE_H - MARGIN - GRAPH_TOP
    ops, base, depth = layout_equation(eq, gtop - graph_height, MARGIN,
                                       PAGE_W - MARGIN)
    textw = PAGE_W - 2.0 * MARGIN
    _layout_table(ops, list(out), dates, MARGIN, base - depth - TABLE_GAP,
                  MARGIN + (textw - COLSEP) / 2.0 + COLSEP)
    return ops


def graph_scale(eq):
    """\\includegraphics[scale=1], or .90 with a long annual series."""
    return 0.90 if (eq.freq == 1 and eq.nobs > 200) else 1.0


# ── Drawing, with matplotlib ──────────────────────────────────────────────

# The standard fonts, and those with their metrics that a machine may have.
_FAMILY = {
    F_SANS: (["Helvetica", "Nimbus Sans", "Liberation Sans", "Arial",
              "DejaVu Sans"], "normal"),
    F_ROMAN: (["Times", "Nimbus Roman", "Liberation Serif", "Times New Roman",
               "STIXGeneral", "DejaVu Serif"], "normal"),
    F_ITALIC: (["Times", "Nimbus Roman", "Liberation Serif", "Times New Roman",
                "STIXGeneral", "DejaVu Serif"], "italic"),
    F_GREEK: (["STIXGeneral", "DejaVu Serif"], "normal"),
}


def draw_ops(fig, ops, page_w=PAGE_W, page_h=PAGE_H):
    """Draw a list of `layout_page` on a figure of page_w x page_h points.

    Each text is drawn as its outline, FITTED TO THE WIDTH IT WAS MEASURED
    WITH: the page keeps its proportions with any font and in any format.
    """
    from matplotlib.font_manager import FontProperties
    from matplotlib.lines import Line2D
    from matplotlib.patches import PathPatch
    from matplotlib.textpath import TextPath
    from matplotlib.transforms import Affine2D

    from matplotlib.font_manager import fontManager
    from matplotlib.textpath import text_to_path

    to_fig = Affine2D().scale(1.0 / page_w, 1.0 / page_h) + fig.transFigure
    have = {f.name for f in fontManager.ttflist}
    props = {}
    for op in ops:
        if op[0] == "line":
            _, x1, y1, x2, y2, lw = op
            fig.add_artist(Line2D([x1, x2], [y1, y2], color="k", linewidth=lw,
                                  solid_capstyle="butt", transform=to_fig))
            continue
        _, x, y, font, size, s, slant = op
        if font not in props:
            family, style = _FAMILY[font]
            props[font] = FontProperties(
                family=[f for f in family if f in have] or ["DejaVu Sans"],
                style=style)
        if font == F_GREEK:
            s_draw = "".join(_SYMBOL_UNICODE.get(c, c) for c in s)
        else:
            s_draw = s
        prop = props[font].copy()
        prop.set_size(size)
        path = TextPath((0, 0), s_draw, prop=prop)
        if len(path.vertices) == 0:
            continue
        # the advance of the text in the font that draws it
        own = text_to_path.get_text_width_height_descent(s_draw, prop, False)[0]
        want = text_width(font, size, s)
        sx = want / own if own > 0.0 and want > 0.0 else 1.0
        tr = (Affine2D().scale(sx, 1.0)
              + Affine2D.from_values(1.0, 0.0, slant, 1.0, 0.0, 0.0)
              + Affine2D().translate(x, y) + to_fig)
        fig.add_artist(PathPatch(path, facecolor="k", edgecolor="none",
                                 linewidth=0.0, transform=tr))


class _Region:
    """A figure that is a region of another: what is placed in it by
    fractions of its own size lands in the region. Positions are scaled;
    sizes of fonts and lines are not."""

    def __init__(self, fig, x, y, w, h, page_w, page_h):
        self._fig = fig
        self._x, self._y = x / page_w, y / page_h
        self._w, self._h = w / page_w, h / page_h

    def __getattr__(self, name):
        return getattr(self._fig, name)

    def add_axes(self, rect, **kw):
        l, b, w, h = rect
        return self._fig.add_axes([self._x + l * self._w, self._y + b * self._h,
                                   w * self._w, h * self._h], **kw)

    def text(self, x, y, s, **kw):
        return self._fig.text(self._x + x * self._w, self._y + y * self._h, s, **kw)

    def set_layout_engine(self, *a, **kw):
        return None


def plot_model_page(eq, residuals, lost=0, npar=0, nlags=0, cbands=0.0,
                    dates=True, fig=None):
    """The page of an estimated model, as fue C draws it (eq_page_pdf): the
    graph of the residuals with their acf and pacf, the equation and the
    table of the residuals at three standard deviations or more.

    eq: the equation (`fue.equation.build`). residuals: a `Tseries` with the
    residuals IN THE UNITS OF THE EQUATION (divided by the scaling factor of
    the series) and the start (begyear, begtime) of the ORIGINAL series;
    lost: the observations lost to differencing before the first residual.
    npar: the ARMA parameters, for the degrees of freedom of Q. dates: the
    table carries the date of each outlier.

    Returns a matplotlib Figure of an A4 landscape page: save it as PDF, PNG
    or SVG.
    """
    import numpy as np
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    from pyfug.graphics import fugplot as fp
    from pyfug.graphics.combined import plot_combined
    from pyfug.statistics import series_size

    freq = int(residuals.freq)
    data = np.asarray(residuals.data, dtype=float)
    begyear, begtime = int(residuals.begyear), int(getattr(residuals, "begtime", 1))

    def date(i):
        k = (begtime - 1) + lost + i
        year, season = begyear + k // freq, k % freq + 1
        return "%d" % year if freq == 1 else "%d/%d" % (season, year)

    mean, sd = float(np.mean(data)), float(np.std(data))
    out = outliers(data, mean, sd, date if dates else None)

    if fig is None:
        fig = Figure(figsize=(PAGE_W / 72.0, PAGE_H / 72.0))
        FigureCanvasAgg(fig)        # the graph measures its title on it
    constant = not sd > 0.0
    L = fp.layout(series_size(len(data) + lost, freq))
    s = graph_scale(eq)
    gh = 0.0 if constant else s * L["H"]
    gtop = PAGE_H - MARGIN - GRAPH_TOP
    if not constant:
        region = _Region(fig, MARGIN, gtop - gh, s * L["W"], gh, PAGE_W, PAGE_H)
        outyear = int(getattr(residuals, "outyear", 0) or 0)
        plot_combined(residuals, npar=npar, tsnobs=len(data) + lost,
                      timeout=lost + (outyear if freq == 1 else 0),
                      nlags=nlags, cbands=cbands, title=eq.residuals,
                      fig=region, percent=bool(eq.sigma_pct))
    draw_ops(fig, layout_page(eq, out, dates, gh))
    return fig
