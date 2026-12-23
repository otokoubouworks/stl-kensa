"""Run all checks and build the result. The result has the same keys for every input."""
from __future__ import annotations

import hashlib

from . import __version__
from .errors import KensaError
from .measure import guess_unit, hole, thin_walls
from .mesh import Mesh
from .reader import read_stl

CHECKS = ("readable", "closed", "orientation", "duplicate_faces", "degenerate_faces", "near_vertices",
          "branch_edges", "parts", "shell_overlap", "self_overlap", "size", "volume", "unit", "thin_wall", "dimensions")
ALLOWABLE = CHECKS[1:9] + ("volume", "unit")
FIELDS = {
    "readable": ("faces_declared", "faces_read", "trailing_bytes", "notes"),
    "closed": ("open_edges", "open_loops", "loops"),
    "orientation": ("flipped_faces", "one_sided", "normal_mismatch"),
    "duplicate_faces": ("count",),
    "degenerate_faces": ("count", "dropped"),
    "near_vertices": ("tolerance_mm", "pairs", "pairs_on_open_edges", "merged", "merge_mm"),
    "branch_edges": ("bad", "touching"),
    "parts": ("count", "expected", "shells", "cavities", "list"),
    "shell_overlap": ("crossing_pairs", "possible_pairs", "examined"),
    "self_overlap": ("crossing_faces", "possible_faces", "at", "examined"),
    "size": ("x_mm", "y_mm", "z_mm", "min", "max"),
    "volume": ("volume_mm3", "area_mm2", "reliable"),
    "unit": ("longest_mm", "guess"),
    "thin_wall": ("limit_mm", "samples", "share_percent", "share_error_percent", "thinnest_mm", "at"),
    "dimensions": ("items", "failed"),
}
ITEM = ("name", "line", "read_as", "unit_assumed", "kind", "axis", "at", "height", "unit", "target", "low", "high", "measured", "diff", "status",
        "reason", "corners", "across_flats", "center", "roundness", "min_diameter", "max_diameter")


def _round(x):
    """9 significant digits: hides the last-bit differences between machines."""
    if isinstance(x, bool) or x is None or isinstance(x, (int, str)):
        return x
    if isinstance(x, float):
        return float("%.9g" % x) + 0.0
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    return [_round(v) for v in x]


def blank(name, settings):
    checks = {}
    for c in CHECKS:
        checks[c] = {"status": "skipped"}
        checks[c].update({f: None for f in FIELDS[c]})
    return dict(tool="stl-kensa", version=__version__, schema=3,
                file=dict(name=name, bytes=None, sha256=None, format=None),
                verdict=None, exit_code=None, failed_checks=[], warned_checks=[],
                error=dict(code=None, detail={}), settings=settings, checks=checks, dimensions=[])


def unreadable(res, err):
    res["verdict"], res["exit_code"] = "unreadable", 2
    res["error"] = dict(code=err.code, detail=_round(err.detail))
    if not err.code.startswith("table_"):
        res["checks"]["readable"].update(status="ng", faces_declared=err.detail.get("declared"),
                                         faces_read=err.detail.get("faces"))
        res["file"]["format"] = err.detail.get("format")
        res["failed_checks"] = ["readable"]
    return res


def inspect(name, data, table=None, origin="data", min_wall=0.8, parts=1, allow=()):
    """parts: expected number, or None for any."""
    items = table or []
    for it in items:                       # the table wins over the default of one part
        if it["kind"] == "parts":
            parts = None
    res = blank(name, dict(min_wall_mm=min_wall, parts_expected=parts, allow=sorted(allow), origin=origin,
                           rounding_mm=None))
    try:
        res["file"].update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        raw = read_stl(data)
    except KensaError as e:
        return unreadable(res, e)
    res["file"]["format"] = raw["format"]
    ck = res["checks"]

    def put(check, status, **num):
        assert set(num) == set(FIELDS[check])
        if status == "ng" and check in allow:
            status = "warn"
        ck[check].update(status=status, **num)

    put("readable", "warn" if raw["notes"] else "ok", faces_declared=raw["declared"], faces_read=len(raw["tri"]),
        trailing_bytes=raw["trailing_bytes"], notes=raw["notes"])
    m = Mesh(raw["tri"], raw["normals"])
    del raw
    res["settings"]["rounding_mm"] = 4 * m.noise
    put("closed", "ok" if m.closed else "ng", open_edges=m.open_edges, open_loops=m.open_loops, loops=m.loops)
    put("orientation", "ng" if m.flipped or m.mobius else "warn" if m.normal_mismatch else "ok",
        flipped_faces=m.flipped, one_sided=m.mobius, normal_mismatch=m.normal_mismatch)
    put("duplicate_faces", "ng" if m.duplicates else "ok", count=m.duplicates)
    # faces without area do no harm if the mesh is closed once they are gone (a thin one goes by splitting its neighbour)
    put("degenerate_faces", "ok" if not m.degenerate else "warn" if m.closed else "ng", count=m.degenerate, dropped=m.dropped)
    tol = max(min(0.001, 1e-5 * m.diag), 2 * m.noise)
    pairs, onopen = m.near_vertices(tol)
    put("near_vertices", "ng" if onopen else "warn" if pairs or m.merged else "ok",
        tolerance_mm=tol, pairs=pairs, pairs_on_open_edges=onopen, merged=m.merged, merge_mm=m.merge_mm)
    put("branch_edges", "ng" if m.branch_edges else "warn" if m.touch_edges else "ok",
        bad=m.branch_edges, touching=m.touch_edges)
    put("parts", "ok" if parts is None or m.parts == parts else "ng",
        count=m.parts, expected=parts, shells=m.shells, cavities=m.cavities, list=m.part_list)
    put("shell_overlap", "ng" if m.crossing else "warn" if m.maybe_overlap or not m.nested_checked else "ok",
        crossing_pairs=m.crossing, possible_pairs=m.maybe_overlap, examined=m.nested_checked)
    s = m.self_cross                       # a warning only; the volume below says what it means
    put("self_overlap", "warn" if s["crossing"] or s["possible"] else "ok" if s["examined"] else "skipped",
        crossing_faces=s["crossing"], possible_faces=s["possible"], at=s["at"], examined=s["examined"])
    size = [float(v) for v in m.extent]
    put("size", "ok", x_mm=size[0], y_mm=size[1], z_mm=size[2],
        min=[float(v) for v in m.lo], max=[float(v) for v in m.hi])
    # zero volume is judged only on a closed mesh; an open one already failed
    flat = abs(m.volume) <= max(size) ** 2 * 4 * m.noise
    put("volume", "ng" if flat and (m.closed or len(m.F) == 0) else "ok",
        volume_mm3=m.volume, area_mm2=m.area, reliable=False if flat else m.volume_reliable)
    longest = max(size)
    unit = guess_unit(longest)
    put("unit", {"m": "ng", "too_big": "ng", "inch_or_m": "warn", "mm": "ok"}[unit], longest_mm=longest, guess=unit)
    if m.solid and not flat and min_wall > 0:
        t = thin_walls(m, min_wall)
        put("thin_wall", "warn" if t["share"] > 0 else "ok", limit_mm=min_wall, samples=t["samples"],
            share_percent=100 * t["share"], share_error_percent=100 * t["share_error"],
            thinnest_mm=t["thinnest_mm"], at=t["at"])
    else:
        ck["thin_wall"]["limit_mm"] = min_wall
    if items:
        shift = {"data": 0 * m.lo, "corner": m.lo, "center": (m.lo + m.hi) / 2}[origin]
        res["dimensions"] = [_judge(it, m, ck, shift) for it in items]
        bad = sum(d["status"] == "ng" for d in res["dimensions"])
        put("dimensions", "ng" if bad else "ok", items=len(items), failed=bad)
    res["failed_checks"] = [c for c in CHECKS if ck[c]["status"] == "ng"]
    res["warned_checks"] = [c for c in CHECKS if ck[c]["status"] == "warn"]
    res["verdict"], res["exit_code"] = ("fail", 1) if res["failed_checks"] else ("pass", 0)
    return _round(res)


def _judge(it, m, ck, shift):
    d = {k: None for k in ITEM}
    d.update({k: it[k] for k in ("name", "line", "read_as", "unit_assumed", "kind", "axis", "at", "height", "unit",
                                 "target", "low", "high")})
    kind, reason, value = it["kind"], None, None
    slack = 4 * m.noise                    # STL keeps about 7 digits; do not fail a part for that
    if kind.startswith("size_"):
        value = ck["size"][kind[-1] + "_mm"]
    elif kind == "parts":
        value, slack = float(m.parts), 0.0
    elif kind == "area":
        value, slack = m.area, 1e-6 * m.area
    elif kind == "volume":
        value, slack = m.volume, 1e-6 * abs(m.volume)
        if ck["volume"]["reliable"] is False:
            reason = "volume_unreliable"
    elif kind == "thin_share":
        value, slack = ck["thin_wall"]["share_percent"], 0.0
        if value is None:
            reason = "not_measured"
    else:
        ax = "XYZ".index(it["axis"])
        rest = [i for i in range(3) if i != ax]
        at = [it["at"][0] + shift[rest[0]], it["at"][1] + shift[rest[1]]]
        h = hole(m, ax, at, None if it["height"] is None else it["height"] + shift[ax])
        reason = h.get("reason")
        value = h.get("diameter")
        d.update({k: h.get(k) for k in ("corners", "across_flats", "center", "roundness", "min_diameter",
                                        "max_diameter")})
        d["height"] = h.get("height", it["height"])
    if value is not None:
        d["measured"], d["diff"] = value, value - it["target"]
        if reason is None and not ((it["low"] is None or value >= it["low"] - slack)
                                   and (it["high"] is None or value <= it["high"] + slack)):
            reason = "out_of_tolerance"
    d["reason"], d["status"] = reason, "ng" if reason else "ok"
    return d
