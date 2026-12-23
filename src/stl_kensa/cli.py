"""Command line. Exit code: 0 pass, 1 fail, 2 unreadable."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

from . import __version__, report
from .errors import KensaError
from .inspect import ALLOWABLE, blank, inspect, unreadable
from .table import read_table


def clean_path(s):
    """cmd.exe turns  "C:\\my dir\\"  into  C:\\my dir"  : drop such stray quotes."""
    return s.strip().strip('"') if '"' in s else s


def output_paths(src, folder):
    """Where --out writes. Works for Windows and POSIX path objects alike."""
    name = src.name[:-4] if src.name.lower().endswith(".stl") else src.name
    return folder / (name + ".kensa.json"), folder / (name + ".kensa.md")


def _parts(s):
    if s == "any":
        return None
    n = int(s)
    if n < 1:
        raise ValueError
    return n


def _wall(s):
    v = float(s)
    if not (math.isfinite(v) and v >= 0):
        raise ValueError
    return v


def _allow(s):
    v = [x for x in s.split(",") if x]
    if not set(v) <= set(ALLOWABLE):
        raise argparse.ArgumentTypeError("choose from " + ",".join(ALLOWABLE))
    return v


TABLE_HELP = """\
寸法の表 / dimension table (--table)
  外寸X 外寸Y 外寸Z    size_x size_y size_z    mm if no unit is given (the output says so)
  体積 表面積          volume area             unit required: mm3 cm3 ml ... / mm2 cm2 ...
  穴の直径             hole                    mm if no unit is given (the output says so)
  部品の数             parts                   no tolerance needed
  薄い所の割合         thin_share              unit required: %

  YAML   - 外寸X=40±0.2          one item per line; {item: , value: , tol: , axis: , at: , height: } also works
         - hole@Z(10,20)=6±0.1   axis, then the other two coordinates in X, Y, Z order; any point in the hole
         - hole@Z(10,20,5)=6±0.1 the third number is the height to measure at (for stepped holes)
  CSV    first line: 項目,値,公差,軸,位置,高さ  or  item,value,tol,axis,at,height
  値 / value             40±0.2  40+-0.2  40+0.2/-0.1  39.8~40.2  <=5  >=5  12.5cm3±1%
  原点: 角 / origin: corner   positions from the smallest corner (corner, center, or data = as in the STL)

  書き損じ・同じ項目の重なり・公差の無い値は、行の番号を出して「読めない」で止まります。
  Misspelled or repeated items and missing tolerances stop with line numbers. Nothing is skipped in silence.
"""


def parser():
    p = argparse.ArgumentParser(prog="stl-kensa", description="STL の検査と寸法の合否 / Check an STL and judge its dimensions.\n"
                                "Exit code: 0 pass, 1 fail, 2 unreadable.", epilog=TABLE_HELP,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("stl", help="STL ファイル / STL file (binary or ASCII)")
    p.add_argument("--table", metavar="FILE", help="寸法の表 / dimension table (.yaml .csv)")
    p.add_argument("--lang", choices=report.LANGS, default="ja")
    p.add_argument("--json", metavar="FILE", help="結果を JSON で書く / write JSON")
    p.add_argument("--report", metavar="FILE", help="報告を書く / write the report (.md or .html)")
    p.add_argument("--out", metavar="DIR", help="JSON と報告を両方この場所へ / write both into this folder")
    p.add_argument("--min-wall", type=_wall, default=0.8, metavar="MM", help="薄い壁の境 / thin wall limit (0.8; 0 = off)")
    p.add_argument("--parts", type=_parts, default=1, metavar="N", help="部品の数 / expected parts (1), or any")
    p.add_argument("--allow", type=_allow, default=[], metavar="CHECK,...",
                   help="否を注意に下げる検査 / lower these checks to warnings: " + ",".join(ALLOWABLE))
    p.add_argument("--version", action="version", version="stl-kensa " + __version__)
    return p


def _load(path, missing, other):
    try:
        if path.is_dir():
            raise KensaError(other)
        return path.read_bytes()
    except FileNotFoundError:
        raise KensaError(missing) from None
    except (OSError, ValueError):
        raise KensaError(other) from None


def run(a):
    src = Path(clean_path(a.stl))
    name = src.name or str(src)
    settings = dict(min_wall_mm=a.min_wall, parts_expected=a.parts, allow=sorted(a.allow), origin="data", rounding_mm=None)
    try:
        items, origin = None, "data"
        if a.table:
            t = Path(clean_path(a.table))
            items, origin = read_table(_load(t, "table_not_found", "table_not_found"), t.suffix)
        data = _load(src, "not_found", "not_file" if src.is_dir() else "cannot_open")
        return inspect(name, data, items, origin, a.min_wall, a.parts, a.allow)
    except KensaError as e:
        return unreadable(blank(name, settings), e)
    except Exception as e:              # never end with a traceback; say it was the tool's fault
        return unreadable(blank(name, settings), KensaError("internal", kind=type(e).__name__))


def _targets(a, p):
    out = []
    src = Path(clean_path(a.stl))
    if a.json:
        out.append((Path(clean_path(a.json)), "json"))
    if a.report:
        r = Path(clean_path(a.report))
        if r.suffix.lower() not in (".md", ".html", ".htm"):
            p.error("--report: .md / .html")
        out.append((r, "md" if r.suffix.lower() == ".md" else "html"))
    if a.out:
        j, m = output_paths(src, Path(clean_path(a.out)))
        out += [(j, "json"), (m, "md")]
    inputs = [src] + ([Path(clean_path(a.table))] if a.table else [])
    seen = set()
    for f, _ in out:
        if any(os.path.realpath(f) == os.path.realpath(i) for i in inputs) or os.path.realpath(f) in seen:
            p.error("output would overwrite another file: %s" % f)
        seen.add(os.path.realpath(f))
    return out


def dump(res):
    return json.dumps(res, ensure_ascii=False, indent=1, allow_nan=False) + "\n"


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")    # a Japanese name on an English console must not stop the check
    p = parser()
    a = p.parse_args(argv)
    targets = _targets(a, p)
    res = run(a)
    code = res["exit_code"]
    make = {"json": lambda: dump(res), "md": lambda: report.markdown(res, a.lang), "html": lambda: report.html_page(res, a.lang)}
    for f, kind in targets:
        try:
            if a.out:
                Path(clean_path(a.out)).mkdir(parents=True, exist_ok=True)
            f.write_bytes(make[kind]().encode("utf-8", "replace"))
        except OSError as e:
            print("stl-kensa: %s: %s" % (f, e.strerror), file=sys.stderr)
            code = 2
    sys.stdout.write(report.text(res, a.lang))
    return code
