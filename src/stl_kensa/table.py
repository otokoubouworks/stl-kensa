"""The table of requested dimensions: YAML or CSV -> list of items."""
from __future__ import annotations

import csv
import io
import math
import re
import unicodedata

from .errors import KensaError

NAMES = {
    "size_x": ("外寸x", "sizex", "size_x", "x"),
    "size_y": ("外寸y", "sizey", "size_y", "y"),
    "size_z": ("外寸z", "sizez", "size_z", "z"),
    "volume": ("体積", "volume"),
    "area": ("表面積", "area", "surfacearea"),
    "hole_diameter": ("穴の直径", "穴径", "穴直径", "holediameter", "hole"),
    "parts": ("部品の数", "部品数", "parts"),
    "thin_share": ("薄い所の割合", "thinshare"),
}
KIND = {n.replace("_", ""): k for k, v in NAMES.items() for n in v}
DIM = {"size_x": 1, "size_y": 1, "size_z": 1, "hole_diameter": 1, "area": 2, "volume": 3,
       "parts": 0, "thin_share": -1}
BASE = {1: "mm", 2: "mm2", 3: "mm3", 0: "", -1: "%"}
_L = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "inch": 25.4, "in": 25.4, '"': 25.4}
UNITS = {k: (1, v) for k, v in _L.items()}
UNITS.update({k + "2": (2, v ** 2) for k, v in _L.items() if k != '"'})
UNITS.update({k + "3": (3, v ** 3) for k, v in _L.items() if k != '"'})
UNITS.update({"ml": (3, 1000.0), "cc": (3, 1000.0), "l": (3, 1e6), "%": (-1, 1.0)})
_N = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?"
_U = r'ml|cc|l|(?:mm|cm|inch|in|m)[23]?|"|%'
NUM = re.compile(rf"({_N})({_U})?", re.A)      # re.A: other scripts' digits are refused, not read in silence
FIELDS = {"item": ("項目", "item", "name"), "value": ("値", "寸法", "value"), "tol": ("公差", "tol", "tolerance"),
          "axis": ("軸", "axis"), "at": ("位置", "at", "position"), "height": ("高さ", "height")}
FIELD = {n: k for k, v in FIELDS.items() for n in v}
ORIGIN = {"データ": "data", "data": "data", "角": "corner", "corner": "corner", "中心": "center", "center": "center"}
ORIGIN_KEYS = ("原点", "origin")
LIST_KEYS = ("寸法", "items", "dimensions")
MAX_BYTES = 1 << 20
MAX_ITEMS = 1000


def _bad(what, text="", *lines):
    raise KensaError("table_syntax", what=what, lines=list(lines), text=str(text)[:120])


def _with_line(line, text, fn, *a):
    """Run fn; an error that does not know its line gets this one."""
    try:
        return fn(*a)
    except KensaError as e:
        if e.code == "table_syntax" and not e.detail["lines"]:
            e.detail["lines"] = [line]
            e.detail["text"] = e.detail["text"] or str(text)[:120]
        raise


def _nfkc(s):
    s = str(s)
    if re.search(r"\d[\u00b2\u00b3\u00b9\u2070-\u2079\u00bc-\u00be\u2150-\u215e]", s):   # 40² must not become 402
        _bad("number", s)
    return unicodedata.normalize("NFKC", s).replace("\u2212", "-").replace("⌀", "φ").replace("∅", "φ")


def _norm(s):
    s = _nfkc(s)
    if re.search(r"[\d.]\s+[\d.]", s):            # "4 0" must not become 40
        _bad("number", s)
    return re.sub(r"\s+", "", s).lower()


def _changed(*texts):
    """Cells that are not read as typed (full width, circled digits, unit signs like \u339c): 'typed -> read', else None."""
    out = []
    for t in texts:
        for c in t if isinstance(t, (list, tuple)) else () if t is None else (t,):
            c = str(c).strip()
            if _nfkc(c).strip() != c:
                out.append("%s \u2192 %s" % (c, _nfkc(c).strip()))
    return ", ".join(out) or None


def _num(s, dim, percent_ok=False):
    """'12.5cm3' -> (value in the base unit, unit as written or None)"""
    m = NUM.fullmatch(s)
    if not m or re.match(r"[+-]?0\d", s):       # "02" is most likely 0.2 with the point lost
        _bad("number")
    v, u = float(m.group(1)), m.group(2)
    if u is not None and not (u == "%" and dim != -1):
        d, f = UNITS[u]
        if d != dim:
            _bad("unit")
        v *= f
    elif u == "%" and not percent_ok:
        _bad("unit")
    if not math.isfinite(v):
        _bad("number")
    return v, u


def _same_scale(units, dim):
    """'39.8~40.2cm', '4±0.2cm': a unit on one side only is fine when it is the base unit, else it could mean either."""
    given = [u for u in units if u is not None]
    if len(given) < len(units) and any(UNITS[u][1] != 1 for u in given):
        _bad("unit_one_side")
    if not given and dim in (2, 3, -1):         # lengths are mm by rule; mm3 or cm3 cannot be guessed
        _bad("no_unit")
    return not given and dim == 1


def _range(value, tol, dim):
    """-> (target, low, high, was the unit left out)"""
    s = _norm(value).lstrip("φ")
    if tol not in (None, ""):
        t = _norm(tol)
        s += t if t[:1] in ("±", "+", "-") else "±" + t
    for a, b in (("+/-", "±"), ("+-", "±"), ("≤", "<="), ("≥", ">="), ("≦", "<="), ("≧", ">=")):
        s = s.replace(a, b)
    if s[:2] in ("<=", ">="):
        v, u = _num(s[2:], dim)
        no_unit = _same_scale([u], dim) if dim else False
        t, lo, hi = (v, None, v) if s[0] == "<" else (v, v, None)
    elif "~" in s:
        a, _, b = s.partition("~")
        (lo, u), (hi, w) = _num(a, dim), _num(b, dim)
        no_unit = _same_scale([u, w], dim) if dim else False
        t = (lo + hi) / 2
        if lo < 0:
            _bad("range")
    else:
        t, lo, hi, no_unit = _plus_minus(s, dim)
    if t < 0 or (lo is not None and hi is not None and lo > hi):
        _bad("range")
    return t, lo, hi, no_unit


def _plus_minus(s, dim):
    m = NUM.match(s)
    if not m:
        _bad("number")
    v, u = _num(m.group(0), dim)
    rest = s[m.end():]
    if not rest:
        if dim == 0:
            return v, v, v, False
        _bad("no_tolerance")
    if rest[0] == "±":
        sides = {"±": rest[1:]}
    else:
        m = re.fullmatch(r"([+-])([^+\-/,]+)[/,]?([+-])([^+\-/,]+)", rest)
        if not m or m.group(1) == m.group(3):
            _bad("tolerance")
        sides = {m.group(1): m.group(2), m.group(3): m.group(4)}
    got, units = {}, []
    for k, x in sides.items():
        bare = re.fullmatch(_N, x)
        if bare and u:                          # a tolerance without a unit takes the unit of the value
            x += u
        t, un = _num(x, dim, percent_ok=True)
        if t < 0:
            _bad("range")
        percent = un == "%" and dim != -1
        got[k] = abs(v) * t / 100 if percent else t
        units.append("%" if percent else None if bare else un)
    if not all(map(math.isfinite, got.values())):
        _bad("number")
    if len(units) == 2 and None in units and units != [None, None] and set(units) != {None, u}:
        _bad("unit_one_side")                   # +0.2/-0.1cm, +1/-0.5%
    no_unit = _same_scale([u] + [x for x in units if x not in (None, "%")], dim) if dim else False
    low = v - got.get("-", got.get("±"))
    if low < 0 and dim > 0 and v >= 0:
        _bad("tolerance_over")
    return v, low, v + got.get("+", got.get("±")), no_unit


def parse_range(value, tol, dim):
    """-> (target, low, high); one side may be None."""
    return _range(value, tol, dim)[:3]


def _position(at):
    if at is None:
        return []
    if isinstance(at, str):
        at = _nfkc(at).strip()
        at = re.split(r"[,;、]", at) if re.search(r"[,;、]", at) else at.split()
    return [_num(_norm(w), 1)[0] for w in at]


def _item(name, value, tol=None, axis=None, at=None, height=None):
    if value is None or str(value).strip() == "":
        _bad("no_value")
    changed = _changed(name, value, tol, axis, at, height)
    label = _nfkc(name).strip()
    n = label.lower()
    m = re.fullmatch(r"(.+?)\s*@\s*([xyz])\s*(?:\(([^)]*)\))?", n)
    if m:
        if axis not in (None, "") or (m.group(3) is not None and at not in (None, "")):
            _bad("position_twice")
        n, axis, at = m.group(1), m.group(2), m.group(3) if m.group(3) is not None else at
    kind = KIND.get(re.sub(r"[\s_]+", "", n))
    if kind is None:
        _bad("unknown_item")
    it = dict(name=label, kind=kind, axis=None, at=None, height=None)
    if kind == "hole_diameter":
        ax = _norm(axis) if axis not in (None, "") else ""
        if ax not in ("x", "y", "z"):
            _bad("axis")
        p = _position(at)
        if height not in (None, ""):
            p = p + [_num(_norm(height), 1)[0]] if len(p) == 2 else []
        if len(p) not in (2, 3):
            _bad("position")
        it.update(axis=ax.upper(), at=p[:2], height=p[2] if len(p) == 3 else None)
    elif any(x not in (None, "") for x in (axis, at, height)):
        _bad("position_not_used")
    dim = DIM[kind]
    it["target"], it["low"], it["high"], it["unit_assumed"] = _range(value, tol, dim)
    it["unit"] = BASE[dim]
    it["read_as"] = changed
    return it


class _Table:
    """Collects the items and refuses a second line for the same thing."""

    def __init__(self):
        self.items, self.seen = [], {}
        self.origin = None

    def add(self, line, text, fn, *a):
        it = _with_line(line, text, fn, *a)
        key = (it["kind"], it["axis"], tuple(it["at"] or ()), it["height"])
        if key in self.seen:
            _bad("same_item", it["name"], self.seen[key], line)
        self.seen[key] = line
        it["line"] = line
        self.items.append(it)
        if len(self.items) > MAX_ITEMS:
            _bad("too_many", "", line)

    def set_origin(self, line, value):
        if self.origin:
            _bad("same_item", "原点 / origin", self.origin[1], line)
        o = ORIGIN.get(_with_line(line, value, _norm, value or ""))
        if o is None:
            _bad("origin", value or "", line)
        self.origin = o, line


def _is_origin(s):
    return unicodedata.normalize("NFKC", s).strip().lower() in ORIGIN_KEYS


def _field(s):
    return FIELD.get(re.sub(r"\s+", "", unicodedata.normalize("NFKC", s)).lower())


def _from_text(s):
    m = re.match(r"\s*([^=<>≤≥≦≧]+?)\s*(=|(?=[<>≤≥≦≧]))(.+)$", s.replace("＝", "=").replace("＜", "<").replace("＞", ">"), re.S)
    if not m:
        _bad("line")
    it = _item(m.group(1), m.group(3))
    it["read_as"] = _changed(s)                  # the whole line: the sign in the middle may be full width too
    return it


# ---- YAML. The node tree is read, not the finished dict: a dict silently keeps only the last of two equal keys
def _line(node):
    return node.start_mark.line + 1


def _text(node):
    """Scalar as typed; None for an empty value."""
    return None if node.tag.endswith(":null") else node.value


def _pairs(node, same=lambda k: k):
    """[(key, value node, line)] of a mapping; the same key twice is an error."""
    out, seen = [], {}
    for k, v in node.value:
        if k.id != "scalar":
            _bad("line", "", _line(k))
        key = same(k.value)
        if key in seen:
            _bad("same_item", k.value, seen[key], _line(k))
        seen[key] = _line(k)
        out.append((k.value, v, _line(k)))
    return out


def _shown(node):
    k, v = node.value[0]
    return v.value if v.id == "scalar" and k.id == "scalar" and _field(k.value) else k.value if k.id == "scalar" else ""


def _from_map(node):
    pairs = _pairs(node, lambda k: _field(k) or k)
    if len(pairs) == 1 and _field(pairs[0][0]) is None and pairs[0][1].id == "scalar":
        return _item(pairs[0][0], _text(pairs[0][1]))
    g = {}
    for k, v, no in pairs:
        f = _field(k)
        if f is None:
            _bad("unknown_field", k, no)
        if v.id == "scalar":
            g[f] = _text(v)
        elif f == "at" and v.id == "sequence" and all(x.id == "scalar" for x in v.value):
            g[f] = [x.value for x in v.value]
        else:
            _bad("line", k, no)
    if "item" not in g:
        _bad("no_item")
    if g["item"] is None:
        _bad("no_item")
    return _item(g["item"], *(g.get(k) for k in ("value", "tol", "axis", "at", "height")))


def _yaml(text):
    import yaml
    try:
        for e in yaml.parse(text, Loader=yaml.SafeLoader):
            if isinstance(e, yaml.AliasEvent) or getattr(e, "tag", None) not in (None, "!"):
                _bad("yaml_feature", "", e.start_mark.line + 1)
        doc = yaml.compose(text, Loader=yaml.SafeLoader)
    except (yaml.YAMLError, RecursionError, ValueError) as e:
        mark = getattr(e, "problem_mark", None) or getattr(e, "context_mark", None)
        if mark:
            _bad("yaml", "", mark.line + 1)
        if isinstance(e, yaml.reader.ReaderError):
            _bad("yaml", "", text.count("\n", 0, e.position) + 1)
        _bad("yaml")
    t = _Table()
    if doc is None:
        return t
    rows = []
    if doc.id == "sequence":
        rows = doc.value
    elif doc.id == "mapping":
        for k, v, no in _pairs(doc, lambda k: "origin" if _is_origin(k) else k):
            if _is_origin(k):
                t.set_origin(no, v.value if v.id == "scalar" else None)
            elif k.strip().lower() in LIST_KEYS and v.id == "sequence":
                rows = rows + v.value
            elif v.id == "scalar":
                t.add(no, k, _item, k, _text(v))
            else:
                _bad("line", k, no)
    else:
        _bad("line", doc.value, _line(doc))
    for x in rows:
        if x.id == "scalar" and _text(x) is not None:
            t.add(_line(x), x.value, _from_text, x.value)
        elif x.id == "mapping" and x.value:
            t.add(_line(x), _shown(x), _from_map, x)
        else:
            _bad("line", "", _line(x))
    return t


def _csv(text):
    t, head, no = _Table(), None, 1
    r = csv.reader(io.StringIO(text, newline=""), strict=True)
    while True:
        no = r.line_num + 1
        try:
            row = next(r)
        except StopIteration:
            return t
        except csv.Error:
            _bad("csv", "", no)
        row = [c.strip() for c in row]
        shown = ",".join(row)
        if not any(row) or row[0].startswith("#"):
            continue
        if _is_origin(row[0]):
            if any(row[2:]):
                _bad("csv_columns", shown, no)
            t.set_origin(no, row[1] if len(row) > 1 else None)
            continue
        if head is None and _field(row[0]) == "item":
            head = [_field(c) for c in row]
            if None in head or len(set(head)) != len(head):
                _bad("unknown_field", shown, no)
            continue
        if head is None:                       # no header: one "name=value" per line
            if any(row[1:]):
                _bad("csv_header", shown, no)
            t.add(no, shown, _from_text, row[0])
            continue
        if len(row) > len(head) and any(row[len(head):]):
            _bad("csv_columns", shown, no)
        g = dict(zip(head, row))
        t.add(no, shown, _item, *(g.get(k) for k in ("item", "value", "tol", "axis", "at", "height")))


def read_table(data, suffix):
    """bytes, '.yaml' / '.yml' / '.csv' -> (items, origin)"""
    if len(data) > MAX_BYTES:
        _bad("too_big", len(data))
    for enc in ("utf-8-sig", "cp932"):          # Excel in Japan saves CSV as cp932
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            pass
    else:
        _bad("encoding")
    if suffix.lower() in (".yaml", ".yml"):
        t = _yaml(text)
    elif suffix.lower() == ".csv":
        t = _csv(text)
    else:
        _bad("suffix", suffix)
    if not t.items:
        _bad("no_items")
    return t.items, t.origin[0] if t.origin else "data"
