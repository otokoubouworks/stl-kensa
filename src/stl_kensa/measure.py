"""Hole diameter, wall thickness, unit guess."""
from __future__ import annotations

import math

import numpy as np

SAMPLES = 4000
ROUNDS = tuple(int("{:06b}".format(k)[::-1], 2) for k in range(64))   # every 64th sample per round, evenly spread
WORK = 10_000_000      # no new round if it would pass this many box tests (long thin triangles)
MIN_CORNERS = 8        # fewer corners than this is not called a circle
MAX_GAP = 60.0         # degrees without a corner
LEVELS = (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8, 0.1, 0.9, 0.05, 0.95)


# ---------- wall thickness ----------
def thin_walls(mesh, limit):
    """Share of the surface whose straight-in distance to the opposite face is under limit."""
    n = SAMPLES
    cdf = np.cumsum(mesh.face_area)
    at = (np.arange(n) + 0.5) / n
    f = np.minimum(np.searchsorted(cdf, at * cdf[-1], side="right"), len(cdf) - 1)
    # evenly spread, fixed points (no random numbers, so the result repeats)
    i = np.arange(1, n + 1)
    u, v = np.sqrt((i * 0.7548776662466927) % 1.0), (i * 0.5698402909980532) % 1.0
    T = mesh.C[mesh.F[f]]
    P = T[:, 0] * (1 - u)[:, None] + T[:, 1] * (u * (1 - v))[:, None] + T[:, 2] * (u * v)[:, None]
    D = -mesh.N[f]
    tree, best, done = mesh._tree(), np.full(n, np.inf), np.zeros(n, bool)
    start = last = tree.work
    for k in ROUNDS:
        if 2 * tree.work - last - start > WORK:         # the next round costs about as much as the last
            break
        last = tree.work
        s = np.arange(k, n, len(ROUNDS))
        r, g, t = tree.hits(P[s], D[s], tmin=4 * mesh.noise)
        r = s[r]
        m = (mesh.N[g] * mesh.N[f[r]]).sum(1) < -0.5    # only a face looking the other way is a wall
        np.minimum.at(best, r[m], t[m])
        done[s] = True
    P, best = P[done], best[done]
    n = len(best)
    hit = np.isfinite(best)
    if not hit.any():
        return dict(samples=n, share=0.0, share_error=3.0 / n, thinnest_mm=None, at=None)
    p = float((best < limit - 1e-4 * limit - 4 * mesh.noise).mean())
    err = 1.96 * math.sqrt(p * (1 - p) / n) if 0 < p < 1 else 3.0 / n
    j = int(np.argmin(best))
    return dict(samples=n, share=p, share_error=err, thinnest_mm=float(best[j]),
                at=[float(x) for x in P[j] + mesh.lo])


# ---------- unit ----------
def guess_unit(longest):
    """Only a guess from the longest side."""
    if longest < 0.1:
        return "m"
    if longest < 3:
        return "inch_or_m"
    if longest <= 1000:
        return "mm"
    return "too_big"


# ---------- hole ----------
def _slice(mesh, ax, h):
    """Closed outlines where the plane ax=h cuts the mesh. Corner points in the other two axes."""
    F = mesh.F
    up = mesh.V[:, ax] >= h
    U = up[F]
    k = U.sum(1)
    F, U, k = F[(k == 1) | (k == 2)], U[(k == 1) | (k == 2)], k[(k == 1) | (k == 2)]
    if len(F) == 0:
        return []
    lone = np.argmax(U == (k == 1)[:, None], axis=1)     # the vertex alone on its side
    i = np.arange(len(F))
    p, q, r = F[i, lone], F[i, (lone + 1) % 3], F[i, (lone + 2) % 3]
    ends = np.stack([np.minimum(p, q) * mesh.nv + np.maximum(p, q),
                     np.minimum(p, r) * mesh.nv + np.maximum(p, r)], axis=1)
    keys, idx = np.unique(ends, return_inverse=True)
    idx = idx.reshape(-1, 2)
    a, b = mesh.V[keys // mesh.nv], mesh.V[keys % mesh.nv]
    t = (h - a[:, ax]) / (b[:, ax] - a[:, ax])
    pts = (a + (b - a) * t[:, None])[:, [j for j in range(3) if j != ax]]
    at = [[] for _ in range(len(keys))]
    for s, (x, y) in enumerate(idx.tolist()):
        at[x].append((s, y))
        at[y].append((s, x))
    used = np.zeros(len(F), bool)
    loops = []
    for s0, (x0, y0) in enumerate(idx.tolist()):
        if used[s0]:
            continue
        used[s0] = True
        path, cur = [x0], y0
        while cur != x0:
            path.append(cur)
            nx = next(((s, y) for s, y in at[cur] if not used[s]), None)
            if nx is None:
                path = None
                break
            used[nx[0]] = True
            cur = nx[1]
        if path and len(path) >= 3:
            loops.append(pts[path])
    return loops


def _area(L):
    x, y = L[:, 0] - L[0, 0], L[:, 1] - L[0, 1]
    return abs(float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())) / 2


def _contains(L, p):
    a, b = L, np.roll(L, -1, axis=0)
    m = (a[:, 1] > p[1]) != (b[:, 1] > p[1])
    a, b = a[m], b[m]
    x = a[:, 0] + (p[1] - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
    return int((x > p[0]).sum()) % 2 == 1


def _corners(L, tol):
    """Drop points that lie on a straight run (they come from the triangles' diagonals)."""
    L = L[np.linalg.norm(L - np.roll(L, 1, axis=0), axis=1) > tol]
    if len(L) < 3:
        return L
    start = int(np.argmax(np.linalg.norm(L - L.mean(0), axis=1)))
    L = np.roll(L, -start, axis=0)
    out, i, n = [L[0]], 0, len(L)
    P = np.vstack([L, L[:1]])
    while i < n:
        j = i + 1
        while j < n:
            d = P[j + 1] - P[i]
            ln = math.hypot(d[0], d[1])
            w = P[i + 1:j + 1] - P[i]
            if ln <= tol or np.abs(w[:, 0] * d[1] - w[:, 1] * d[0]).max() / ln > tol:
                break
            j += 1
        if j < n:
            out.append(P[j])
        i = j
    return np.array(out)


def _circle(L, tol):
    C = _corners(L, tol)
    if len(C) < MIN_CORNERS:
        return dict(corners=len(C), reason="few_corners")
    m = C.mean(0)
    q = C - m
    x = np.linalg.lstsq(np.c_[2 * q, np.ones(len(q))], (q ** 2).sum(1), rcond=None)[0]
    rad = math.sqrt(max(0.0, x[2] + x[0] ** 2 + x[1] ** 2))
    cen = m + x[:2]
    v = C - cen
    off = float(np.abs(np.hypot(v[:, 0], v[:, 1]) - rad).max())
    ang = np.sort(np.degrees(np.arctan2(v[:, 1], v[:, 0])))
    gap = float(np.diff(np.r_[ang, ang[0] + 360]).max())
    w = np.roll(C, -1, axis=0) - C
    flat = np.abs(v[:, 0] * w[:, 1] - v[:, 1] * w[:, 0]) / np.hypot(w[:, 0], w[:, 1])
    reason = None
    if off > max(0.02, 0.02 * rad):
        reason = "not_round"
    elif gap > MAX_GAP:
        reason = "gap"
    return dict(corners=len(C), diameter=2 * rad, across_flats=2 * float(flat.min()),
                center=[float(c) for c in cen], roundness=off, reason=reason)


def hole(mesh, ax, at, height=None):
    """Diameter of the round hole that contains point `at`, looking along axis ax."""
    at = np.asarray(at, float)
    lo, ext = mesh.lo[ax], mesh.extent[ax]
    hs = [height] if height is not None else [lo + ext * f for f in LEVELS]
    found, why = [], "no_hole"
    for h in hs:
        inside = [L for L in _slice(mesh, ax, h) if _contains(L, at)]
        if len(inside) % 2:
            why = "in_material" if why == "no_hole" else why
            continue
        if not inside:
            continue
        c = _circle(min(inside, key=_area), 4 * mesh.noise)
        c["height"] = float(h)
        found.append(c)
    if not found:
        return dict(reason=why)
    best = dict(next((c for c in found if c["reason"] is None), found[0]))
    ds = [c["diameter"] for c in found if c["reason"] is None]
    best["min_diameter"], best["max_diameter"] = (min(ds), max(ds)) if ds else (None, None)
    return best
