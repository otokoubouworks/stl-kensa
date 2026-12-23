"""Does a shell cut into itself? Looks for pairs of faces that meet anywhere but at a corner or side they share.
A rough look: it gives up on big meshes and on shapes that would take too long."""
from __future__ import annotations

import time

import numpy as np

from .bvh import _cross, _dot, _spread

MAX_FACES = 200000
MAX_WORK = 30_000_000   # box pairs + LOOK * face pairs + FACE * those left after a quick look; long thin faces bring in n * n
LOOK, FACE = 2, 8
MAX_SECONDS = 9.0       # looked at between batches, so the check ends within 10 s; only a slow or busy computer gets here before MAX_WORK
CHUNK = 1 << 16         # pairs handled at once


def _levels(lo, hi):
    """Box tree over neighbours: per level the low and high corners as (3, n). float32 is enough, the boxes are padded."""
    out = [(lo.T.astype(np.float32), hi.T.astype(np.float32))]
    while out[-1][0].shape[1] > 1:
        a, b = out[-1]
        st = np.arange(0, a.shape[1], 2)
        out.append((np.minimum.reduceat(a, st, axis=1), np.maximum.reduceat(b, st, axis=1)))
    return out


def _hopeless(lo, hi):
    """Would the work clearly pass MAX_WORK? Guessed from 64 evenly spaced faces, so that long thin shapes stop at once.
    The 6 worst are left out: a few huge faces among many small ones are no trouble."""
    n = lo.shape[1]
    if (LOOK + 1) * n * n / 2 <= MAX_WORK:
        return False
    met = np.sort([np.count_nonzero(np.logical_and.reduce([(lo[x] <= hi[x, i]) & (hi[x] >= lo[x, i]) for x in range(3)]))
                   for i in np.linspace(0, n - 1, 64).astype(int)])[:-6]
    return (LOOK + 1) * met.mean() * n / 2 > 2 * MAX_WORK


def _inside(X, T, N, margin):
    """Is X (on the plane of T) inside the triangle, at least margin away from its sides?"""
    ok = np.ones(len(X), bool)
    for c in range(3):
        a = T[:, c]
        e = T[:, (c + 1) % 3] - a
        ok &= _dot(_cross(e, X - a), N) >= margin * np.sqrt(_dot(e, e))
    return ok


def _meet(A, B, N, noise, sides=(0, 1, 2), corners=(0, 1, 2)):
    """Sides of A against the faces B with unit normals N. -> (cuts through, meets at all, a point)"""
    cut, meet = np.zeros(len(A), bool), np.zeros(len(A), bool)
    at = np.zeros((len(A), 3))
    d = np.stack([_dot(A[:, c] - B[:, 0], N) for c in range(3)], axis=1)
    near = 2 * noise
    for c in sides:
        k = (c + 1) % 3
        i = np.nonzero(d[:, c] * d[:, k] < 0)[0]
        if len(i):
            p, q = d[i, c], d[i, k]
            X = A[i, c] + (A[i, k] - A[i, c]) * (p / (p - q))[:, None]
            deep = np.minimum(np.abs(p), np.abs(q)) > 8 * noise
            m = _inside(X, B[i], N[i], -near)
            cut[i[deep & _inside(X, B[i], N[i], 8 * noise)]] = True
            at[i[m]] = X[m]
            meet[i[m]] = True
    for c in corners:
        i = np.nonzero(np.abs(d[:, c]) <= near)[0]      # a corner lying on the face
        if len(i):
            m = _inside(A[i, c], B[i], N[i], -near)
            at[i[m]] = A[i[m], c]
            meet[i[m]] = True
    return cut, meet, at


def _one_side(A, B, N, noise, corners=(0, 1, 2), **_):
    """Do these corners of A all lie clearly on one side of the plane of B?"""
    d = np.stack([_dot(A[:, c] - B[:, 0], N) for c in corners])
    return (d.min(0) > 4 * noise) | (d.max(0) < -4 * noise)


class _FarSide:
    """Box of the side opposite each corner: faces with a common corner meet elsewhere only if such a side reaches the other face."""

    def __init__(self, T, lo, hi, noise):
        P, Q = T[:, [1, 2, 0]], T[:, [2, 0, 1]]
        self.lo, self.hi = (np.minimum(P, Q) - 4 * noise).reshape(-1, 3).T, (np.maximum(P, Q) + 4 * noise).reshape(-1, 3).T
        self.flo, self.fhi = lo, hi

    def reach(self, i, c, j, can):
        """Mark in can the pairs (face i seen from its corner c, face j) that can touch."""
        s, k = 3 * i + c, np.arange(len(i))
        for x in range(3):
            m = (self.lo[x][s] <= self.fhi[x][j]) & (self.flo[x][j] <= self.hi[x][s])
            s, j, k = s[m], j[m], k[m]
        can[k] = True


def _both_ways(A, B, NA, NB, ga, gb, noise, **which):
    """A against B and B against A; a face without height (ga, gb False) has no plane to meet."""
    c1, m1, x1 = _meet(A, B, NB, noise, **which)
    c2, m2, x2 = _meet(B, A, NA, noise, **which)
    c1, m1, c2, m2 = c1 & gb, m1 & gb, c2 & ga, m2 & ga
    return c1 | c2, m1 | m2 | c1 | c2, np.where(m1[:, None], x1, x2)


def _from_corner(T, k):
    """The same triangles, listed from corner k on."""
    return T[np.arange(len(T))[:, None], (k[:, None] + np.arange(3)) % 3]


def self_cross(T, F, N, area, shell, noise):
    """-> dict(examined, crossing, possible, at). Two faces lying in one plane are not compared."""
    out = dict(examined=False, crossing=0, possible=0, at=None)
    n = len(F)
    if n > MAX_FACES:
        return out
    c = T.mean(1)
    w = float(np.ptp(c, axis=0).max()) or 1.0
    q = ((c - c.min(0)) / w * ((1 << 21) - 1)).astype(np.int64)
    o = np.argsort(_spread(q[:, 0]) | (_spread(q[:, 1]) << np.uint64(1)) | (_spread(q[:, 2]) << np.uint64(2)), kind="stable")
    T, F, N, shell = T[o], F[o], N[o], shell[o]
    longest = np.sqrt(np.max([_dot(T[:, i] - T[:, i - 1], T[:, i] - T[:, i - 1]) for i in range(3)], axis=0))
    good = 2 * area[o] > 2 * noise * longest            # a face without height has no usable plane
    F = F.astype(np.int32)
    lv = _levels(T.min(1) - 2 * noise, T.max(1) + 2 * noise)
    if _hopeless(*lv[0]):
        return out
    far = _FarSide(T, *lv[0], noise)
    work, first, stop = 0, None, time.perf_counter() + MAX_SECONDS
    todo = [(len(lv) - 1, np.zeros(1, np.int32), np.zeros(1, np.int32))]
    while todo:
        k, a, b = todo.pop()
        if len(a) > CHUNK:
            h = len(a) // 2
            todo += [(k, a[h:], b[h:]), (k, a[:h], b[:h])]
            continue
        if k:
            k -= 1
            lo, hi = lv[k]
            a, b = 2 * a, 2 * b
            a, b = np.concatenate([a, a, a + 1, a + 1]), np.concatenate([b, b + 1, b, b + 1])
            m = (b < lo.shape[1]) & (a <= b)
            a, b = a[m], b[m]
            work += len(a)
            for i in range(3):
                m = (lo[i][a] <= hi[i][b]) & (lo[i][b] <= hi[i][a])
                a, b = a[m], b[m]
            if len(a):
                todo.append((k, a, b))
            if work > MAX_WORK or time.perf_counter() > stop:
                return out
            continue
        m = (a < b) & (shell[a] == shell[b])
        a, b = a[m], b[m]
        same = (F[a][:, :, None] == F[b][:, None, :]).reshape(-1, 9)
        shared = same.sum(1)
        # two faces with one common corner meet elsewhere only if the far side of one runs into the other
        for num, which in ((0, {}), (1, dict(sides=(1,), corners=(1, 2)))):
            m = shared == num
            i, j = a[m], b[m]
            work += LOOK * len(i)
            if num:
                c = np.argmax(same[m], axis=1)
                can = np.zeros(len(i), bool)
                far.reach(i, c // 3, j, can)
                far.reach(j, c % 3, i, can)
                i, j, c = i[can], j[can], c[can]
                A, B = _from_corner(T[i], c // 3), _from_corner(T[j], c % 3)
            else:
                A, B = T[i], T[j]
            for _ in range(2):                  # once from each face of the pair
                m = ~(good[j] & _one_side(A, B, N[j], noise, **which))
                i, j, A, B = j[m], i[m], B[m], A[m]
            work += FACE * len(i)
            if work > MAX_WORK or time.perf_counter() > stop:
                return out
            if not len(i):
                continue
            cut, meet, x = _both_ways(A, B, N[i], N[j], good[i], good[j], noise, **which)
            out["crossing"] += int(cut.sum())
            out["possible"] += int((meet & ~cut).sum())
            if meet.any() and (first is None or (cut.any() and not first)):
                first = bool(cut.any())
                out["at"] = [float(v) for v in x[int(np.argmax(cut if first else meet))]]
    out["examined"] = True
    return out
