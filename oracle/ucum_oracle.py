#!/usr/bin/env python3
"""Exact UCUM reference oracle (stdlib only).

Implements The Unified Code for Units of Measure (version given by the loaded
ucum-essence.xml, 2.2 at time of writing) with exact rational arithmetic
(fractions.Fraction).  Decimal factors in the essence file are parsed exactly.

Scope / design decisions (each traceable to the spec, see SOURCES.md):
  * Grammar: the BNF of spec section 2.2 (Exhibit 1), lexical rules of
    sections 1-10.  Case-sensitive (c/s) by default; case-insensitive (c/i)
    symbols available with mode="ci" (separate code system, never mixed).
  * Two documented grammar EXTENSIONS, both required by the official
    functional tests and by UCUM's own "common units" usage: an annotation
    directly after a bare number ("10{a}", "1{c}") or after a closing
    parenthesis ("(m){a}").  Results carry flag "grammar_extension" when used.
    Pass strict_bnf=True to reject them.
  * Prefix/atom split: section 4.4 literally (longest prefix whose remainder is
    a METRIC atom; else the whole symbol must be an atom).
  * Exponents: any integer (section 9).  The spec sets no bound; for evaluation
    the oracle refuses |exp| > EXP_EVAL_LIMIT (flag, not an invalidity).
  * Special units (sections 21-23): converted through their functions with the
    prefix / numeric scale alpha of section 22.4.  Cel, [degF], [degRe] are
    exact (affine with rational offsets).  Logarithmic / trigonometric / sqrt
    functions are evaluated with decimal at 60 digits and marked exact=False
    unless the result is provably rational.  A special unit used in any other
    algebraic combination (Cel/h, [pH].L, Cel2) is syntactically valid but has
    no defined semantics (section 22.1) -> "special_in_algebra", not
    convertible.
  * Arbitrary units (sections 24-26): two readings are reported.
      strict     -- section 25: "any term involving arbitrary units is itself an
                    arbitrary unit and is not comparable with any other
                    arbitrary unit or term" -> never convertible unless the two
                    expressions denote the identical unit (factor 1, same atoms).
      pragmatic  -- each arbitrary atom is its own independent base dimension
                    ([IU]/mL -> [IU]/L converts by 1000; [IU] ~ [iU] because
                    the essence defines [IU] := 1 [iU]).  This is what most
                    implementations do.
  * mol is NOT a base unit in UCUM: mol := 6.02214076e23 (10*23), i.e. a
    dimensionless count.  Mass <-> amount (g <-> mol) needs a molar mass and is
    NOT a UCUM conversion; convert() never does it.
"""
from __future__ import annotations

import decimal
import os
import re
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction

NS = {"u": "http://unitsofmeasure.org/ucum-essence"}
DEFAULT_ESSENCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "ucum-essence.xml")
EXP_EVAL_LIMIT = 1000
_DCTX = decimal.Context(prec=60)


class UcumError(Exception):
    pass


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def frac(s) -> Fraction:
    """Exact parse of a decimal / scientific string (or pass-through)."""
    if isinstance(s, Fraction):
        return s
    if isinstance(s, int):
        return Fraction(s)
    return Fraction(str(s).strip())


def frac_to_str(f: Fraction, sig: int = 30) -> str:
    """Exact decimal if terminating, else ~ approximation with `sig` digits."""
    if f == 0:
        return "0"
    n, d = f.numerator, f.denominator
    d2 = d
    for p in (2, 5):
        while d2 % p == 0:
            d2 //= p
    if d2 == 1:
        # terminating decimal: exact
        dec = decimal.Decimal(n) / decimal.Decimal(d) if True else None
        with decimal.localcontext() as c:
            c.prec = 10000
            dec = decimal.Decimal(n) / decimal.Decimal(d)
        s = format(dec.normalize(), "f") if abs(dec.adjusted()) < 25 else format(dec.normalize(), "E")
        return s
    with decimal.localcontext() as c:
        c.prec = sig
        dec = decimal.Decimal(n) / decimal.Decimal(d)
    return "~" + (format(dec, "f") if abs(dec.adjusted()) < 25 else format(dec, "E"))


def dims_mul(a: dict, b: dict, k: int = 1) -> dict:
    r = dict(a)
    for key, v in b.items():
        r[key] = r.get(key, 0) + k * v
        if r[key] == 0:
            del r[key]
    return r


def dims_pow(a: dict, k: int) -> dict:
    return {key: v * k for key, v in a.items()} if k else {}


def dims_str(d: dict) -> str:
    if not d:
        return "1"
    return ".".join(f"{k}{'' if v == 1 else v}" for k, v in sorted(d.items()))


# --------------------------------------------------------------------------
# essence
# --------------------------------------------------------------------------
class Atom:
    __slots__ = ("code", "CODE", "name", "metric", "special", "arbitrary", "base", "dim",
                 "value", "unit", "func", "func_value", "func_unit", "cls", "prop", "print")

    def __repr__(self):
        return f"Atom({self.code})"


class Essence:
    def __init__(self, path: str = DEFAULT_ESSENCE):
        root = ET.parse(path).getroot()
        self.version = root.get("version")
        self.revision_date = root.get("revision-date")
        self.prefixes = {}      # code -> (Fraction, name)
        self.prefixes_ci = {}   # CODE.upper() -> code
        for p in root.findall("u:prefix", NS):
            v = p.find("u:value", NS).get("value")
            self.prefixes[p.get("Code")] = (frac(v), p.find("u:name", NS).text)
            self.prefixes_ci[p.get("CODE").upper()] = p.get("Code")
        self.atoms = {}
        self.atoms_ci = {}      # CODE.upper() -> code (first wins; dups are synonyms)
        self.notes = []
        for b in root.findall("u:base-unit", NS):
            a = Atom()
            a.code, a.CODE = b.get("Code"), b.get("CODE")
            a.name = b.find("u:name", NS).text
            a.metric, a.special, a.arbitrary, a.base = True, False, False, True
            a.dim = b.get("dim")
            a.value, a.unit, a.func = Fraction(1), None, None
            a.cls, a.prop = "base", b.find("u:property", NS).text
            self.atoms[a.code] = a
        for u in root.findall("u:unit", NS):
            a = Atom()
            a.code, a.CODE = u.get("Code"), u.get("CODE")
            a.name = u.find("u:name", NS).text
            a.metric = u.get("isMetric") == "yes"
            a.special = u.get("isSpecial") == "yes"
            a.arbitrary = u.get("isArbitrary") == "yes"
            a.base = False
            a.cls = u.get("class")
            pe = u.find("u:property", NS)
            a.prop = pe.text if pe is not None else None
            v = u.find("u:value", NS)
            a.func = None
            if a.special:
                f = v.find("u:function", NS)
                text = v.get("Unit")
                m = re.fullmatch(r"([0-9A-Za-z]+)\(([0-9.eE+-]+) (.+)\)", text)
                if not m:
                    raise UcumError(f"cannot read special definition {text!r} for {a.code}")
                fn_text, val_text, unit_text = m.groups()
                a.func = f.get("name")
                a.func_value = frac(val_text)
                a.func_unit = unit_text
                if frac(f.get("value")) != a.func_value or f.get("Unit") != unit_text:
                    self.notes.append(
                        f"{a.code}: <function value={f.get('value')!r} Unit={f.get('Unit')!r}> disagrees with "
                        f"definition text {text!r}; oracle uses the definition text (matches spec table)")
                a.value, a.unit = None, None
            else:
                a.value = frac(v.get("value"))
                a.unit = v.get("Unit")
            self.atoms[a.code] = a
        for code, a in self.atoms.items():
            key = a.CODE.upper()
            if a.CODE != a.CODE.upper():
                self.notes.append(f"{code}: case-insensitive CODE {a.CODE!r} is not upper case")
            if key in self.atoms_ci and key not in ("L", "[IU]"):
                self.notes.append(f"c/i collision {key}: {self.atoms_ci[key]} vs {code}")
            self.atoms_ci.setdefault(key, code)
        self._canon = {}
        self._resolving = set()

    # canonical value of an atom: (factor, dims, special_info)
    def atom_canon(self, code: str):
        if code in self._canon:
            return self._canon[code]
        if code in self._resolving:
            raise UcumError(f"definition cycle at {code}")
        self._resolving.add(code)
        a = self.atoms[code]
        try:
            if a.base:
                res = (Fraction(1), {code: 1})
            elif a.special:
                r = evaluate(parse(a.func_unit, self), self)
                if r["special_atoms"]:
                    raise UcumError(f"special unit {code} defined via special unit")
                res = (a.func_value * r["factor"], r["dims"])
            elif a.arbitrary and a.unit == "1":
                res = (Fraction(1), {code: 1})
            else:
                r = evaluate(parse(a.unit, self), self)
                if r["special_atoms"]:
                    raise UcumError(f"unit {code} defined via special unit")
                res = (a.value * r["factor"], r["dims"])
        finally:
            self._resolving.discard(code)
        self._canon[code] = res
        return res


_ESSENCE = None


def essence() -> Essence:
    global _ESSENCE
    if _ESSENCE is None:
        _ESSENCE = Essence()
    return _ESSENCE


# --------------------------------------------------------------------------
# lexer / parser  (AST as tuples)
#   ('factor', int, annot|None)
#   ('unit', prefix|None, atom, exp, annot|None, text)
#   ('annot', text)
#   ('group', term, annot|None)
#   term = list of (op, component), op in (None, '.', '/'); first op None or '/'
# --------------------------------------------------------------------------
_STOP = set("./(){}+-[]")


class Parser:
    def __init__(self, s: str, ess: Essence, mode: str = "cs", strict_bnf: bool = False):
        self.s, self.i, self.ess, self.mode, self.strict = s, 0, ess, mode, strict_bnf
        self.flags = set()

    def err(self, msg):
        raise UcumError(f"{msg} at position {self.i} in {self.s!r}")

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def parse(self):
        s = self.s
        for ch in s:
            o = ord(ch)
            if o < 33 or o > 126:
                if ch in " \t\r\n":
                    raise UcumError(f"whitespace is not allowed in a unit term: {s!r}")
                raise UcumError(f"character {ch!r} (U+{o:04X}) is outside ASCII 33-126: {s!r}")
        if s == "":
            raise UcumError("empty string is not a UCUM term (BNF <main-term>); "
                            "HL7 v3/FHIR conventions may treat a missing unit as '1'")
        term = []
        if self.peek() == "/":
            self.i += 1
            term = self.parse_term(lead="/")
        else:
            term = self.parse_term()
        if self.i != len(s):
            if self.peek() == ")":
                self.err("unmatched ')'")
            self.err(f"unexpected {self.peek()!r}")
        return term

    def parse_term(self, lead=None):
        term = [(lead, self.parse_component())]
        while self.peek() in (".", "/") and self.peek() != "":
            op = self.peek()
            self.i += 1
            term.append((op, self.parse_component()))
        return term

    def parse_annotation(self):
        assert self.peek() == "{"
        j = self.i + 1
        while j < len(self.s) and self.s[j] != "}":
            if self.s[j] == "{":
                self.i = j
                self.err("nested '{' in annotation")
            j += 1
        if j >= len(self.s):
            self.err("unterminated annotation")
        text = self.s[self.i + 1:j]
        self.i = j + 1
        if self.peek() == "{":
            self.err("two annotations in a row")
        return text

    def parse_component(self):
        c = self.peek()
        if c == "":
            self.err("expected a unit component, found end of string")
        if c == "(":
            self.i += 1
            if self.peek() == "/":
                self.err("leading '/' is only allowed for the whole expression")
            t = self.parse_term()
            if self.peek() != ")":
                self.err("missing ')'")
            self.i += 1
            ann = None
            if self.peek() == "{":
                if self.strict:
                    self.err("annotation after ')' is not in the BNF")
                self.flags.add("grammar_extension")
                ann = self.parse_annotation()
            return ("group", t, ann)
        if c == "{":
            return ("annot", self.parse_annotation())
        if c in ").+-/}]":
            self.err(f"unexpected {c!r}")
        # lex a symbol run
        start = self.i
        s = self.s
        while self.i < len(s) and (s[self.i] not in _STOP or s[self.i] == "["):
            if s[self.i] == "[":
                j = self.i + 1
                while j < len(s) and s[j] != "]":
                    if s[j] == "[":
                        self.i = j
                        self.err("nested '[' in symbol")
                    j += 1
                if j >= len(s):
                    self.err("unterminated '['")
                self.i = j + 1
            else:
                self.i += 1
        if self.peek() == "]":
            self.err("unmatched ']'")
        run = s[start:self.i]
        if run == "":
            self.err("expected a unit symbol")
        if run.isdigit():
            if self.peek() in ("+", "-"):
                self.err("a number (factor) cannot carry an exponent or sign")
            ann = None
            if self.peek() == "{":
                if self.strict:
                    self.err("annotation after a number is not in the BNF")
                self.flags.add("grammar_extension")
                ann = self.parse_annotation()
            return ("factor", int(run), ann)
        m = re.fullmatch(r"(.*?)([0-9]*)", run, re.S)
        sym, digits = m.group(1), m.group(2)
        # an exponent whose digits sit inside brackets is impossible: run ends with ']' then
        if sym.endswith("]") is False and sym == "":
            self.err("bad symbol")
        exp = 1
        if digits:
            if self.peek() in ("+", "-"):
                self.err("sign after exponent digits")
            exp = int(digits)
        elif self.peek() in ("+", "-"):
            sign = self.peek()
            self.i += 1
            j = self.i
            while self.i < len(s) and s[self.i].isdigit():
                self.i += 1
            if j == self.i:
                self.err(f"'{sign}' must be followed by exponent digits")
            exp = int(s[j:self.i]) * (-1 if sign == "-" else 1)
            if self.i < len(s) and s[self.i] not in "./(){}" :
                self.err("unexpected character after exponent")
        prefix, atom = self.resolve(sym)
        ann = None
        if self.peek() == "{":
            ann = self.parse_annotation()
        if self.peek() == "(":
            self.err("'(' directly after a unit symbol (missing operator)")
        return ("unit", prefix, atom, exp, ann, run)

    def resolve(self, sym):
        ess = self.ess
        if self.mode == "ci":
            key = sym.upper()
            best = None
            for pc, pcode in ess.prefixes_ci.items():
                if key.startswith(pc) and len(key) > len(pc):
                    rest = key[len(pc):]
                    if rest in ess.atoms_ci and ess.atoms[ess.atoms_ci[rest]].metric:
                        if best is None or len(pc) > len(best[0]):
                            best = (pc, pcode, ess.atoms_ci[rest])
            if best:
                return best[1], best[2]
            if key in ess.atoms_ci:
                return None, ess.atoms_ci[key]
            raise UcumError(f"unknown unit symbol {sym!r} (case-insensitive)")
        best = None
        for pc in ess.prefixes:
            if sym.startswith(pc) and len(sym) > len(pc):
                rest = sym[len(pc):]
                if rest in ess.atoms and ess.atoms[rest].metric:
                    if best is None or len(pc) > len(best[0]):
                        best = (pc, rest)
        if best:
            return best
        if sym in ess.atoms:
            return None, sym
        # diagnostics for common errors
        hint = ""
        for pc in ess.prefixes:
            if sym.startswith(pc) and sym[len(pc):] in ess.atoms and not ess.atoms[sym[len(pc):]].metric:
                hint = f" ({sym[len(pc):]!r} is non-metric and cannot take prefix {pc!r})"
        if not hint and sym.upper() in ess.atoms_ci:
            hint = f" (case-insensitive code of {ess.atoms_ci[sym.upper()]!r})"
        raise UcumError(f"unknown unit symbol {sym!r}{hint}")


def parse(s: str, ess: Essence | None = None, mode: str = "cs", strict_bnf: bool = False):
    p = Parser(s, ess or essence(), mode, strict_bnf)
    return p.parse()


def parse_with_flags(s, ess=None, mode="cs", strict_bnf=False):
    p = Parser(s, ess or essence(), mode, strict_bnf)
    t = p.parse()
    return t, p.flags


# --------------------------------------------------------------------------
# evaluation
# --------------------------------------------------------------------------
def evaluate(term, ess: Essence):
    """Return dict(factor, dims, special_atoms[list of (atom, exp, inverted, depth)],
    arbitrary_atoms set, annotations list, numeric_only bool, too_large bool)."""
    info = {"special_atoms": [], "arbitrary_atoms": set(), "annotations": [], "too_large": False}

    def comp(c, depth):
        kind = c[0]
        if kind == "factor":
            if c[2] is not None:
                info["annotations"].append(c[2])
            return Fraction(c[1]), {}
        if kind == "annot":
            info["annotations"].append(c[1])
            return Fraction(1), {}
        if kind == "group":
            if c[2] is not None:
                info["annotations"].append(c[2])
            return term_val(c[1], depth + 1)
        _, prefix, atom, exp, ann, _txt = c
        if ann is not None:
            info["annotations"].append(ann)
        a = ess.atoms[atom]
        if abs(exp) > EXP_EVAL_LIMIT:
            info["too_large"] = True
            return Fraction(1), {}
        pf = ess.prefixes[prefix][0] if prefix else Fraction(1)
        f, d = ess.atom_canon(atom)
        if a.special:
            info["special_atoms"].append((atom, exp, prefix, depth))
        if a.arbitrary:
            info["arbitrary_atoms"].add(atom)
        for k in d:
            if ess.atoms[k].arbitrary:
                info["arbitrary_atoms"].add(k)
        return (pf * f) ** exp, dims_pow(d, exp)

    def term_val(t, depth):
        f, d = Fraction(1), {}
        for op, c in t:
            cf, cd = comp(c, depth)
            if op == "/":
                f, d = f / cf, dims_mul(d, cd, -1)
                if c[0] == "unit" and ess.atoms[c[2]].special:
                    info["special_atoms"][-1] = info["special_atoms"][-1] + ("inverted",)
            else:
                f, d = f * cf, dims_mul(d, cd)
        return f, d

    f, d = term_val(term, 0)
    info["factor"], info["dims"] = f, d
    return info


def special_shape(term, ess):
    """If the term is (numbers / dimensionless proper units) x ONE special atom with
    exponent 1, multiplied (not divided), return (atom, alpha) else None."""
    found = None
    alpha = Fraction(1)
    for op, c in term:
        if c[0] == "unit" and ess.atoms[c[2]].special:
            if found or op == "/" or c[3] != 1:
                return None
            found = c[2]
            alpha *= ess.prefixes[c[1]][0] if c[1] else 1
        elif c[0] in ("factor",):
            alpha = alpha / c[1] if op == "/" else alpha * c[1]
        elif c[0] == "annot":
            pass
        elif c[0] == "unit":
            a = ess.atoms[c[2]]
            f, d = ess.atom_canon(c[2])
            if d or a.arbitrary:
                return None
            pf = ess.prefixes[c[1]][0] if c[1] else 1
            v = (pf * f) ** c[3]
            alpha = alpha / v if op == "/" else alpha * v
        else:
            return None
    return (found, alpha) if found else None


# --------------------------------------------------------------------------
# public API
# --------------------------------------------------------------------------
def analyse(s: str, mode: str = "cs", strict_bnf: bool = False) -> dict:
    """Validate and canonicalise a unit string."""
    ess = essence()
    out = {"unit": s, "mode": mode}
    try:
        term, flags = parse_with_flags(s, ess, mode, strict_bnf)
    except UcumError as e:
        out.update(valid=False, error=str(e))
        return out
    out["valid"] = True
    out["flags"] = sorted(flags)
    info = evaluate(term, ess)
    if info["too_large"]:
        out["flags"] = sorted(flags | {"exponent_beyond_evaluation_limit"})
        out["evaluable"] = False
        return out
    out["evaluable"] = True
    out["annotations"] = info["annotations"]
    out["arbitrary_atoms"] = sorted(info["arbitrary_atoms"])
    sp = info["special_atoms"]
    if sp:
        shape = special_shape(term, ess)
        if shape:
            atom, alpha = shape
            a = ess.atoms[atom]
            f, d = ess.atom_canon(atom)
            out.update(kind="special", special_atom=atom, special_function=a.func,
                       special_scale=str(alpha), corresponding_unit_factor=str(f),
                       canonical_units=dims_str(d), dims=d)
        else:
            out.update(kind="special_in_algebra", special_atoms=[x[0] for x in sp],
                       note="special unit combined algebraically: no defined semantics (UCUM section 22.1)")
        return out
    out["kind"] = "arbitrary" if info["arbitrary_atoms"] else "proper"
    out["factor"] = info["factor"]
    out["factor_str"] = frac_to_str(info["factor"])
    out["dims"] = info["dims"]
    out["canonical_units"] = dims_str(info["dims"])
    out["display"] = display_name(term, ess)
    return out


def is_valid(s, mode="cs", strict_bnf=False) -> bool:
    return analyse(s, mode, strict_bnf)["valid"]


# special functions: name -> (to_special f(x), from_special finv(y)); x = m/u
def _D(x):
    if isinstance(x, Fraction):
        return _DCTX.divide(decimal.Decimal(x.numerator), decimal.Decimal(x.denominator))
    return decimal.Decimal(x)


def _ln(x):
    return _D(x).ln(_DCTX)


def _lg(x):
    return _D(x).log10(_DCTX)


def _pow10(y):
    y = frac(y) if not isinstance(y, decimal.Decimal) else y
    if isinstance(y, Fraction) and y.denominator == 1:
        return Fraction(10) ** y.numerator
    return _DCTX.power(decimal.Decimal(10), _D(y))


def _exp(y):
    return _D(y).exp(_DCTX)


def _tan(x):
    # Taylor-free: use sin/cos via decimal series
    x = _D(x)
    with decimal.localcontext(_DCTX):
        sinx, cosx, term, i = decimal.Decimal(0), decimal.Decimal(0), decimal.Decimal(1), 0
        s, c = decimal.Decimal(0), decimal.Decimal(0)
        t = decimal.Decimal(1)
        n = 0
        while True:
            # cos terms n even, sin terms n odd
            if n % 4 == 0:
                c += t
            elif n % 4 == 1:
                s += t
            elif n % 4 == 2:
                c -= t
            else:
                s -= t
            n += 1
            t = t * x / n
            if abs(t) < decimal.Decimal(10) ** -70:
                break
        return s / c


def _atan(y):
    y = _D(y)
    with decimal.localcontext(_DCTX):
        # Newton on tan(x) - y
        x = decimal.Decimal(float(y)).__class__(str(__import__("math").atan(float(y))))
        for _ in range(8):
            t = _tan(x)
            x = x - (t - y) / (1 + t * t)
        return x


SPECIAL_FUNCS = {
    "Cel": (lambda x: x - Fraction("273.15"), lambda y: y + Fraction("273.15")),
    "degF": (lambda x: x - Fraction("459.67"), lambda y: y + Fraction("459.67")),
    "degRe": (lambda x: x - Fraction("218.52"), lambda y: y + Fraction("218.52")),
    "pH": (lambda x: -_lg(x), lambda y: _pow10(-y)),
    "ln": (lambda x: _ln(x), lambda y: _exp(y)),
    "lg": (lambda x: _lg(x), lambda y: _pow10(y)),
    "lgTimes2": (lambda x: 2 * _lg(x), lambda y: _pow10(y / 2)),
    "ld": (lambda x: _ln(x) / _ln(2), lambda y: _DCTX.power(decimal.Decimal(2), _D(y))),
    "tanTimes100": (lambda x: 100 * _tan(x), lambda y: _atan(_D(y) / 100)),
    "100tan": (lambda x: 100 * _tan(x), lambda y: _atan(_D(y) / 100)),
    "sqrt": (lambda x: _D(x).sqrt(_DCTX), lambda y: y * y),
    "hpX": (lambda x: -_lg(x), lambda y: _pow10(-y)),
    "hpC": (lambda x: -_ln(x) / _ln(100), lambda y: _exp(-_D(y) * _ln(100))),
    "hpM": (lambda x: -_ln(x) / _ln(1000), lambda y: _exp(-_D(y) * _ln(1000))),
    "hpQ": (lambda x: -_ln(x) / _ln(50000), lambda y: _exp(-_D(y) * _ln(50000))),
}


def _to_canonical(value, a):
    """value in unit a -> (magnitude in canonical units) [Fraction or Decimal]."""
    if a["kind"] == "special":
        ess = essence()
        atom = ess.atoms[a["special_atom"]]
        alpha = frac(a["special_scale"])
        finv = SPECIAL_FUNCS[atom.func][1]
        y = alpha * value if isinstance(value, Fraction) else _D(alpha) * value
        x = finv(y)
        u = frac(a["corresponding_unit_factor"])
        return x * u if isinstance(x, Fraction) else x * _D(u)
    return value * a["factor"] if isinstance(value, Fraction) else value * _D(a["factor"])


def _from_canonical(mag, a):
    if a["kind"] == "special":
        ess = essence()
        atom = ess.atoms[a["special_atom"]]
        alpha = frac(a["special_scale"])
        f = SPECIAL_FUNCS[atom.func][0]
        u = frac(a["corresponding_unit_factor"])
        x = mag / u if isinstance(mag, Fraction) else mag / _D(u)
        y = f(x)
        return y / alpha if isinstance(y, Fraction) else y / _D(alpha)
    return mag / a["factor"] if isinstance(mag, Fraction) else mag / _D(a["factor"])


def convert(value, src: str, dst: str, arbitrary: str = "pragmatic", mode: str = "cs") -> dict:
    """Convert value (exact decimal string / Fraction) from src to dst.
    Returns dict(ok, value (Fraction|Decimal), exact, factor (if linear), reason)."""
    a, b = analyse(src, mode), analyse(dst, mode)
    out = {"src": src, "dst": dst, "arbitrary_mode": arbitrary}
    for x, nm in ((a, "src"), (b, "dst")):
        if not x["valid"]:
            out.update(ok=False, reason=f"{nm} invalid: {x['error']}")
            return out
        if not x.get("evaluable", True):
            out.update(ok=False, reason=f"{nm} not evaluable (exponent limit)")
            return out
        if x["kind"] == "special_in_algebra":
            out.update(ok=False, reason=f"{nm} uses a special unit inside an algebraic term (no semantics)")
            return out
    if a["dims"] != b["dims"]:
        out.update(ok=False, reason=f"not commensurable: {a['canonical_units']} vs {b['canonical_units']}")
        return out
    arb = a.get("arbitrary_atoms") or b.get("arbitrary_atoms")
    if arb and arbitrary == "strict":
        same = (a["kind"] != "special" and b["kind"] != "special" and a["factor"] == b["factor"])
        if not same:
            out.update(ok=False, reason="arbitrary units are not comparable (UCUM section 25, strict reading)")
            return out
    v = frac(value) if not isinstance(value, decimal.Decimal) else value
    if a["kind"] != "special" and b["kind"] != "special":
        fac = a["factor"] / b["factor"]
        out.update(ok=True, value=v * fac if isinstance(v, Fraction) else v * _D(fac), exact=isinstance(v, Fraction),
                   factor=fac, linear=True)
        return out
    if a["kind"] == "special" and b["kind"] == "special" and a["special_atom"] == b["special_atom"]:
        # same special atom, different scale (prefix / factor): x' = x * alpha_src / alpha_dst exactly
        fac = frac(a["special_scale"]) / frac(b["special_scale"])
        out.update(ok=True, value=v * fac if isinstance(v, Fraction) else v * _D(fac),
                   exact=isinstance(v, Fraction), factor=fac, linear=True,
                   note="same special atom: only the scale (prefix/factor) differs")
        return out
    mag = _to_canonical(v, a)
    res = _from_canonical(mag, b)
    out.update(ok=True, value=res, exact=isinstance(res, Fraction), linear=False)
    return out


# --------------------------------------------------------------------------
# display names (format of the functional tests / Ucum-java analyse)
# --------------------------------------------------------------------------
def display_name(term, ess) -> str:
    if not term:
        return "(unity)"

    def comp(c):
        if c[0] == "factor":
            return str(c[1])
        if c[0] == "annot":
            return "{" + c[1] + "}"
        if c[0] == "group":
            return "(" + term_s(c[1]) + ")"
        _, prefix, atom, exp, ann, _t = c
        nm = (ess.prefixes[prefix][1] if prefix else "") + ess.atoms[atom].name
        if exp != 1:
            nm += f" ^ {exp}"
        return "(" + nm + ")"

    def term_s(t):
        parts = []
        for op, c in t:
            if op is None:
                parts.append(comp(c))
            elif op == "/" and not parts:
                parts.append("/ " + comp(c))
            else:
                parts.append((" * " if op == "." else " / ") + comp(c))
        return "".join(parts)

    return term_s(term)


def display(s: str) -> str:
    if s == "":
        return "(unity)"
    return display_name(parse(s), essence())


# --------------------------------------------------------------------------
if __name__ == "__main__":
    import json
    for arg in sys.argv[1:]:
        if "->" in arg:
            v, rest = arg.split(" ", 1) if " " in arg else ("1", arg)
            s, d = rest.split("->")
            r = convert(v, s, d)
            if "value" in r and isinstance(r["value"], Fraction):
                r["value"] = frac_to_str(r["value"])
            print(json.dumps(r, default=str))
        else:
            print(json.dumps(analyse(arg), default=str))
