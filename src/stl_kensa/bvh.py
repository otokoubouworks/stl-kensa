"""Rays against triangles, all in numpy: a balanced box tree over triangles sorted along a Z curve."""
from __future__ import annotations

import numpy as np

LEAF = 8
BATCH = 256
FACE = 4              # one face test costs about as much as this many box tests
MAX_PAIRS = 1 << 19   # split the batch when more ray-box pairs than this are alive


def _spread(x):
    x = x.astype(np.uint64)
    for s, m in ((32, 0x1F00000000FFFF), (16, 0x1F0000FF0000FF), (8, 0x100F00F00F00F00F),
                 (4, 0x10C30C30C30C30C3), (2, 0x1249249249249249)):
        x = (x | (x << np.uint64(s))) & np.uint64(m)
    return x


def _dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def _cross(a, b):
    out = np.empty_like(a)
    for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)):
        out[:, i] = a[:, j] * b[:, k] - a[:, k] * b[:, j]
    return out


class Bvh:
    def __init__(self, T):
        c = T.mean(1)
        lo, w = c.min(0), np.ptp(c, axis=0).max()
        q = ((c - lo) / (w if w > 0 else 1) * ((1 << 21) - 1)).astype(np.int64)
        z = _spread(q[:, 0]) | (_spread(q[:, 1]) << np.uint64(1)) | (_spread(q[:, 2]) << np.uint64(2))
        self.order = np.argsort(z, kind="stable")
        self.T = T[self.order]
        n = len(T)
        st = np.arange(0, n, LEAF)
        L = [(np.minimum.reduceat(self.T.min(1), st), np.maximum.reduceat(self.T.max(1), st))]
        while len(L[-1][0]) > 1:
            a, b = L[-1]
            st = np.arange(0, len(a), 2)
            L.append((np.minimum.reduceat(a, st), np.maximum.reduceat(b, st)))
        self.levels = L
        self.work = 0                    # ray-box pairs and FACE * ray-face pairs so far
        self.pad = 1e-9 * float(max(np.ptp(T.reshape(-1, 3), axis=0).max(), 1e-300))

    def hits(self, P, D, tmin=0.0, tmax=np.inf):
        """All crossings of rays P + t D (tmin < t < tmax). -> ray number, face number, t"""
        R, F, S = [], [], []
        for i in range(0, len(P), BATCH):
            r, f, t = self._batch(P[i:i + BATCH], D[i:i + BATCH], tmin, tmax)
            R.append(r + i)
            F.append(self.order[f])
            S.append(t)
        if not R:
            return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0)
        return np.concatenate(R), np.concatenate(F), np.concatenate(S)

    def _batch(self, P, D, tmin, tmax):
        with np.errstate(divide="ignore"):
            inv = 1.0 / D
        r = np.arange(len(P))
        node = np.zeros(len(P), np.int64)
        for lv in range(len(self.levels) - 1, -1, -1):
            lo, hi = self.levels[lv]
            if lv < len(self.levels) - 1:
                r = np.repeat(r, 2)
                node = np.repeat(node * 2, 2)
                node[1::2] += 1
                m = node < len(lo)
                r, node = r[m], node[m]
            self.work += len(r)
            with np.errstate(invalid="ignore"):
                a = (lo[node] - self.pad - P[r]) * inv[r]
                b = (hi[node] + self.pad - P[r]) * inv[r]
            near = np.fmax.reduce(np.fmin(a, b), axis=1)
            far = np.fmin.reduce(np.fmax(a, b), axis=1)
            m = (near <= far) & (far >= tmin) & (near <= tmax)
            r, node = r[m], node[m]
            if len(r) > MAX_PAIRS and len(P) > 1:
                h = len(P) // 2
                a = self._batch(P[:h], D[:h], tmin, tmax)
                b = self._batch(P[h:], D[h:], tmin, tmax)
                return np.r_[a[0], b[0] + h], np.r_[a[1], b[1]], np.r_[a[2], b[2]]
        f = (node[:, None] * LEAF + np.arange(LEAF)).reshape(-1)
        r = np.repeat(r, LEAF)
        m = f < len(self.T)
        r, f = r[m], f[m]
        self.work += FACE * len(f)
        # test in stages and drop the misses early: long thin triangles bring in many candidates
        T0, d = self.T[f, 0], D[r]
        e2 = self.T[f, 2] - T0
        s = P[r] - T0
        p = _cross(d, e2)
        e1 = self.T[f, 1] - T0
        det, u = _dot(e1, p), _dot(s, p)
        size = np.sqrt(_dot(e1, e1) * _dot(e2, e2))
        ok = (np.abs(det) > 1e-12 * size) & (u * np.sign(det) >= -1e-12 * np.abs(det)) & (np.abs(u) <= (1 + 1e-12) * np.abs(det))
        r, f, d, s, e1, e2, det, u = r[ok], f[ok], d[ok], s[ok], e1[ok], e2[ok], det[ok], u[ok]
        q = _cross(s, e1)
        u, v, t = u / det, _dot(d, q) / det, _dot(e2, q) / det
        ok = (v >= -1e-12) & (u + v <= 1 + 1e-12) & (t > tmin) & (t < tmax)
        return r[ok], f[ok], t[ok]
