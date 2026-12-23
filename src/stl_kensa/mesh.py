"""Topology and size of a triangle mesh. numpy only."""
from __future__ import annotations

import numpy as np

from .bvh import Bvh
from .selfcross import self_cross

_K = [np.uint64(k) for k in (0x9E3779B97F4A7C15, 0xBF58476D1CE4E5B9, 0x94D049BB133111EB)]
_S = np.uint64(32)
MAX_SHELLS_NESTED = 20000
MAX_SHELLS_OVERLAP = 3000
MAX_PAIRS = 300        # shell pairs with overlapping boxes that are examined edge by edge
MAX_EDGES = 200000
LISTED = 10
MERGE = 0.0001         # mm; points this close are taken as one, only when the mesh is open as written (less for parts under 1 mm)
MAX_MERGE_PAIRS = 40000000


def weld(P):
    """Give the same number to exactly equal points. -> (ids, index of one representative each)"""
    P = P + 0.0                       # -0.0 -> +0.0
    u = P.view(np.uint32 if P.dtype == np.float32 else np.uint64).reshape(-1, 3)
    h = np.zeros(len(P), np.uint64)
    for i in range(3):
        h = (h + u[:, i].astype(np.uint64)) * _K[i]
        h ^= h >> _S
    order = np.argsort(h, kind="stable")
    new = np.ones(len(P), bool)
    new[1:] = h[order][1:] != h[order][:-1]
    rep = order[new]
    ids = np.empty(len(P), np.int64)
    ids[order] = np.cumsum(new) - 1
    if not (P[rep][ids] == P).all():  # hash collision: slow exact way
        _, rep, ids = np.unique(P, axis=0, return_index=True, return_inverse=True)
        ids = ids.reshape(-1)
    return ids, rep


def renumber(n, *lists):
    """Numbers below n -> (those in use, in order; the lists with each number replaced by its place among them)"""
    used = np.zeros(n, bool)
    for x in lists:
        used[x] = True
    ids = np.nonzero(used)[0]
    place = np.zeros(n, np.int64)
    place[ids] = np.arange(len(ids))
    return ids, [place[x] for x in lists]


def components(n, a, b):
    """Connected components: smallest member number as the label."""
    p = np.arange(n)
    while len(a):
        pa, pb = p[a], p[b]
        m = pa != pb
        a, b, pa, pb = a[m], b[m], pa[m], pb[m]
        np.minimum.at(p, np.maximum(pa, pb), np.minimum(pa, pb))
        while True:
            q = p[p]
            if (q == p).all():
                break
            p = q
    return p


def close_groups(P, tol):
    """Points linked by gaps of at most tol get the same number (that of one member).
    A chain that spreads wider than 2 * tol is left alone. -> numbers, or None if there are too many pairs."""
    n = len(P)
    P = P - P.min(0)
    cell = max(16 * tol, float(P.max()) / (1 << 20))
    q = P / cell
    g = np.floor(q).astype(np.int64)
    q -= g
    B, rim = 1 << 21, tol / cell * 1.001
    g += 1
    key = (g[:, 0] * B + g[:, 1]) * B + g[:, 2]
    o = np.argsort(key, kind="stable")
    ks, Q, q = key[o], P[o], q[o]
    idx, left, A, D = np.arange(n), MAX_MERGE_PAIRS, [], []
    for step in range(27):
        d = (step // 9 - 1, step // 3 % 3 - 1, step % 3 - 1)
        if d < (0, 0, 0):                 # the opposite step finds the same pairs
            continue
        src = idx
        if d == (0, 0, 0):
            last = np.nonzero(np.r_[ks[1:] != ks[:-1], True])[0] + 1       # end of each cell
            lo, hi = idx + 1, np.repeat(last, np.diff(np.r_[0, last]))
        else:
            m = np.ones(n, bool)          # only points next to that side of their cell
            for i in range(3):
                if d[i]:
                    m &= q[:, i] >= 1 - rim if d[i] > 0 else q[:, i] <= rim
            src = np.nonzero(m)[0]
            want = ks[src] + (d[0] * B + d[1]) * B + d[2]
            lo, hi = np.searchsorted(ks, want, side="left"), np.searchsorted(ks, want, side="right")
        c = np.maximum(hi - lo, 0)
        left -= int(c.sum())
        if left < 0:
            return None
        end = np.cumsum(c)
        st = 0
        while st < len(c):                # in slices, to keep the memory small
            en = max(st + 1, int(np.searchsorted(end, (end[st - 1] if st else 0) + (1 << 22), side="right")))
            k = c[st:en]
            a = np.repeat(src[st:en], k)
            b = np.repeat(lo[st:en] - (np.cumsum(k) - k), k) + np.arange(len(a))
            m = dot(Q[a] - Q[b], Q[a] - Q[b]) <= tol * tol
            A.append(a[m])
            D.append(b[m])
            st = en
    lab = components(n, np.concatenate(A), np.concatenate(D))
    lo, hi = np.full((n, 3), np.inf), np.full((n, 3), -np.inf)
    for i in range(3):
        np.minimum.at(lo[:, i], lab, Q[:, i])
        np.maximum.at(hi[:, i], lab, Q[:, i])
    wide = np.linalg.norm(hi[lab] - lo[lab], axis=1) > 2 * tol
    lab[wide] = idx[wide]
    out = np.empty(n, np.int64)
    out[o] = o[lab]
    return out


def cross(a, b):
    return np.stack([a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1],
                     a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2],
                     a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], axis=1)


def dot(a, b):
    return np.einsum("ij,ij->i", a, b)


class Mesh:
    def __init__(self, tri, normals):
        self.nfile = len(tri)
        ids, rep = weld(tri.reshape(-1, 3))
        self.V = tri.reshape(-1, 3)[rep].astype(np.float64)
        F = ids.reshape(-1, 3)
        self.nv = len(self.V)
        self.merged = self.dropped = 0
        self._place(F)
        self.merge_mm = min(MERGE, MERGE * self.diag)
        self._degenerate(F)
        self._normals(F, normals)
        self._keep(F[~self.pinched])
        if not self.closed:
            self._second_look(F)
        self._loops()
        self._shells()

    def _place(self, F):
        """Size and rounding from the corners that are really used: a face shrunk to a point or a line has no shape."""
        use = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]
        used = np.zeros(self.nv, bool)
        used[(use if len(use) else F).reshape(-1)] = True
        self.used = used
        P = self.V if used.all() else self.V[used]
        self.lo, self.hi = P.min(0), P.max(0)
        self.extent = self.hi - self.lo
        self.diag = float(np.linalg.norm(self.extent))
        # one step of float32 at the largest coordinate: finer than this means nothing in an STL
        self.noise = float(np.abs(P).max()) * 2.0 ** -23
        self.C = self.V - self.lo     # moved near the origin to keep digits

    def _keep(self, F):
        self._duplicates(F)
        self._edges()

    def _second_look(self, F):
        """The mesh is open as written. Does it close without the flat faces, or with points merge_mm apart made one?
        The first way that closes it is used; if none does, everything stays as written."""
        first = dict(self.__dict__)
        if self._without_flat(F):
            return
        self.__dict__.update(first)
        o = renumber(self.nv, *self.one)[0]                # corners on open edges
        group = close_groups(self.V[o], self.merge_mm) if len(o) and self.merge_mm > 0 else None
        if group is not None and (group != np.arange(len(o))).any():
            ids = np.arange(self.nv)
            ids[o] = o[group]
            merged = int((ids != np.arange(self.nv)).sum())
            F = ids[F]
            self._place(F)
            self._degenerate(F)
            del self._geo
            self._keep(F[~self.pinched])
            if self.closed or self._without_flat(F):
                self.merged = merged
                return
        self.__dict__.update(first)

    def _without_flat(self, F):
        flat = self.flat
        if not (flat & ~self.pinched).any() or flat.all():
            return False
        F = F[~flat]
        self._keep(F)
        if not self.closed:
            return False
        self.dropped = int(flat.sum())
        self._place(F)
        return True

    # ---- faces
    def _degenerate(self, F):
        a, b, c = (self.C[F[:, i]] for i in range(3))
        n = cross(b - a, c - a)
        l2 = np.maximum(np.maximum(dot(b - a, b - a), dot(c - b, c - b)), dot(a - c, a - c))
        n2 = np.sqrt(dot(n, n))
        self.pinched = (F[:, 0] == F[:, 1]) | (F[:, 1] == F[:, 2]) | (F[:, 2] == F[:, 0])
        self.flat = (n2 <= 2 * self.noise * np.sqrt(l2)) | self.pinched   # height of the triangle within rounding
        self.degenerate = int(self.flat.sum())
        self.dropped = int(self.pinched.sum())
        self._geo = n, n2, self.flat

    def _normals(self, F, normals):
        """Written normals that point away from the winding (zero normals are allowed)."""
        n, n2, bad = self._geo
        with np.errstate(over="ignore", invalid="ignore"):
            d = dot(normals.astype(np.float64), n)
            ln = np.sqrt(dot(normals.astype(np.float64), normals.astype(np.float64)))
            self.normal_mismatch = int(((~(d >= 0.5 * ln * n2)) & ~bad).sum())
        del self._geo

    def _duplicates(self, F):
        """Faces on the same three points. Same way round: keep one. Opposite pairs cancel out."""
        if len(F) == 0:
            self.F, self.duplicates = F, 0
            return
        s = np.sort(F, axis=1)
        even = ((F[:, 0] == s[:, 0]) & (F[:, 1] == s[:, 1])) | ((F[:, 1] == s[:, 0]) & (F[:, 2] == s[:, 1])) \
            | ((F[:, 2] == s[:, 0]) & (F[:, 0] == s[:, 1]))
        k = s[:, 0] * self.nv + s[:, 1]
        o = np.lexsort((s[:, 2], k))
        new = np.ones(len(F), bool)
        new[1:] = (k[o][1:] != k[o][:-1]) | (s[o, 2][1:] != s[o, 2][:-1])
        st = np.nonzero(new)[0]
        self.duplicates = int(len(F) - len(st))
        if self.duplicates == 0:
            self.F = F
            return
        net = np.add.reduceat(np.where(even[o], 1, -1), st)
        # representative with the winning direction
        g = np.cumsum(new) - 1
        want = np.where(even[o], 1, -1) == np.sign(net)[g]
        cand = np.nonzero(want)[0]
        gg = g[cand]
        first = np.ones(len(cand), bool)
        first[1:] = gg[1:] != gg[:-1]
        self.F = F[np.sort(o[cand[first]])]

    # ---- edges
    def _edges(self):
        F, nf = self.F, len(self.F)
        self.open_edges = self.open_loops = self.branch_edges = self.touch_edges = 0
        self.loops = []
        self.open_vertices = np.zeros(0, np.int64)
        self.a = self.b = np.zeros(0, np.int64)
        self.one = self.a, self.a
        self.same = np.zeros(0, bool)
        if nf == 0:
            self.links = self.a, self.b
            return
        s = np.concatenate([F[:, 0], F[:, 1], F[:, 2]])
        e = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
        face = np.tile(np.arange(nf), 3)
        k = np.minimum(s, e) * self.nv + np.maximum(s, e)
        o = np.argsort(k, kind="stable")
        ks = k[o]
        st = np.nonzero(np.r_[True, ks[1:] != ks[:-1]])[0]
        cnt = np.diff(np.r_[st, len(ks)])
        d = np.where(s < e, 1, -1)[o]
        net = np.add.reduceat(d, st)
        fo = face[o]
        two = st[cnt == 2]
        self.a, self.b = fo[two], fo[two + 1]
        self.same = d[two] == d[two + 1]                # same direction twice: one of them is flipped
        # faces joined through any shared edge
        nxt = np.nonzero(np.r_[ks[1:] == ks[:-1], False])[0]
        self.links = fo[nxt], fo[nxt + 1]
        self.branch_edges = int(((cnt > 2) & (net != 0)).sum())
        self.touch_edges = int(((cnt > 2) & (net == 0)).sum())
        # half edges on edges not shared by exactly two faces
        g = np.repeat(np.arange(len(st)), cnt)
        odd = cnt[g] != 2
        self.odd_half = g[odd], fo[odd], d[odd]
        one = o[st[cnt == 1]]
        self.open_edges = len(one)
        self.one = s[one], e[one]

    def _loops(self):
        """Outlines of the holes, longest first."""
        p, q = self.one
        if len(p):
            self.open_vertices, (a, b) = renumber(self.nv, p, q)
            lab = components(len(self.open_vertices), a, b)
            roots, (li,) = renumber(len(lab), lab[a])
            self.open_loops = len(roots)
            length = np.bincount(li, np.linalg.norm(self.V[p] - self.V[q], axis=1), len(roots))
            mid = (self.V[p] + self.V[q]) / 2
            num = np.bincount(li, minlength=len(roots))
            cen = np.stack([np.bincount(li, mid[:, i], len(roots)) / num for i in range(3)], axis=1)
            big = np.arange(len(roots))
            if len(big) > LISTED:
                big = np.nonzero(length >= np.partition(length, -LISTED)[-LISTED])[0]
            for i in big[np.lexsort((cen[big, 2], cen[big, 1], cen[big, 0], -length[big]))[:LISTED]]:
                self.loops.append(dict(edges=int(num[i]), length_mm=float(length[i]),
                                       center=[float(x) for x in cen[i]]))

    # ---- shells
    def _shells(self):
        F, nf = self.F, len(self.F)
        self.flipped = self.shells = self.cavities = self.parts = 0
        self.nested_checked = True
        self.mobius = False
        self.crossing = self.maybe_overlap = 0
        self.self_cross = dict(examined=False, crossing=0, possible=0, at=None)
        self.part_list = []
        self.volume = self.area = 0.0
        self.bvh = None
        if nf == 0:
            return
        T = self.C[F]
        e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
        n = cross(e1, e2)
        ln = np.sqrt(dot(n, n))
        self.face_area = ln / 2
        self.N = n / np.where(ln == 0, 1, ln)[:, None]
        self.area = float(self.face_area.sum())
        vol6 = dot(T[:, 0], n)
        self.volume = float(vol6.sum() / 6)
        # two-sided cover: node f = face as written, f+nf = face turned over
        a, b, sm = self.a, self.b, self.same
        lab = components(2 * nf, np.r_[a, a + nf], np.r_[np.where(sm, b + nf, b), np.where(sm, b, b + nf)])
        up, dn = lab[:nf], lab[nf:]
        self.mobius = bool((up == dn).any())
        pid = np.minimum(up, dn)                        # patch of faces whose turning is tied together
        turn = up > dn                                  # relative turning inside the patch
        _, patch = np.unique(pid, return_inverse=True)
        patch = patch.reshape(-1)
        npatch = int(patch.max()) + 1
        sg = np.where(turn, -1, 1)
        pv = np.bincount(patch, vol6 * sg, npatch) / 6
        nturn = np.bincount(patch, turn, npatch).astype(np.int64)
        nall = np.bincount(patch, minlength=npatch)
        closed = np.ones(npatch, bool)
        g, hf, hd = self.odd_half
        if len(g):
            key = g * npatch + patch[hf]
            u, inv = np.unique(key, return_inverse=True)
            bal = np.bincount(inv.reshape(-1), hd * sg[hf], len(u))
            closed[u[bal != 0] % npatch] = False
        self.patch_closed = closed
        lo = np.full((npatch, 3), np.inf)
        hi = np.full((npatch, 3), -np.inf)
        np.minimum.at(lo, patch, T.min(1))
        np.maximum.at(hi, patch, T.max(1))
        depth, crossing = np.zeros(npatch, np.int64), 0
        if npatch > 1:
            depth, crossing = self._nesting(T, patch, npatch, closed, pv, sg, lo, hi)
        want = np.where(depth % 2 == 1, -1, 1)
        # number of faces to turn over so that the patch looks the right way
        keep = np.sign(pv) == want
        fl = np.where(closed & (pv != 0), np.where(keep, nturn, nall - nturn), np.minimum(nturn, nall - nturn))
        self.flipped = int(fl.sum())
        self.crossing = crossing
        # parts: shells joined through any edge, without the walls of cavities
        lab = components(nf, *self.links)
        roots, sh = np.unique(lab, return_inverse=True)
        sh = sh.reshape(-1)
        self.shells = len(roots)
        self.self_cross = self_cross(T, F, self.N, self.face_area, sh, self.noise)
        if self.self_cross["at"]:
            self.self_cross["at"] = [x + float(o) for x, o in zip(self.self_cross["at"], self.lo)]
        first = np.full(self.shells, npatch)
        np.minimum.at(first, sh, patch)
        sdepth = np.full(self.shells, 1 << 30)
        np.minimum.at(sdepth, sh, depth[patch])
        cav = (sdepth % 2 == 1) & closed[first]
        self.cavities = int(cav.sum())
        self.parts = int((~cav).sum())
        sv = np.bincount(sh, vol6, self.shells) / 6
        slo = np.full((self.shells, 3), np.inf)
        shi = np.full((self.shells, 3), -np.inf)
        np.minimum.at(slo, sh, T.min(1))
        np.maximum.at(shi, sh, T.max(1))
        nfs = np.bincount(sh, minlength=self.shells)
        ps = np.nonzero(~cav)[0]
        for i in ps[np.lexsort((slo[ps, 2], slo[ps, 1], slo[ps, 0], -np.abs(sv[ps])))][:LISTED]:
            self.part_list.append(dict(faces=int(nfs[i]), volume_mm3=float(sv[i]),
                                       min=[float(x) for x in slo[i] + self.lo],
                                       max=[float(x) for x in shi[i] + self.lo]))
        if 1 < len(ps) <= MAX_SHELLS_OVERLAP:
            L, H = slo[ps], shi[ps]
            pairs = []
            for i in range(len(ps) - 1):
                w = np.minimum(H[i], H[i + 1:]) - np.maximum(L[i], L[i + 1:])
                pairs += [(i, i + 1 + int(j)) for j in np.nonzero((w > 8 * self.noise).all(1))[0]]
            self._crossing(T, sh, ps, L, H, pairs)
        elif len(ps) > MAX_SHELLS_OVERLAP:
            self.nested_checked = False

    def _crossing(self, T, sh, ps, L, H, pairs):
        """Does an edge of one shell run through the inside of a face of the other?"""
        if not pairs:
            return
        if len(pairs) > MAX_PAIRS:
            self.maybe_overlap = len(pairs)
            return
        tlo, thi, tree, eps = T.min(1), T.max(1), self._tree(T), 8 * self.noise
        budget, found = MAX_EDGES, 0
        for i, j in pairs:
            lo, hi = np.maximum(L[i], L[j]), np.minimum(H[i], H[j])
            f = np.nonzero(((sh == ps[i]) | (sh == ps[j])) & ((tlo <= hi) & (thi >= lo)).all(1))[0]
            budget -= 6 * len(f)
            if budget < 0:
                self.maybe_overlap += 1
                continue
            # the three sides of each face, and the three lines from a corner to the middle of the far side
            A, B = T[f], np.roll(T[f], -1, axis=1)
            P = np.concatenate([A, A], axis=1).reshape(-1, 3)
            D = np.concatenate([B, (B + np.roll(A, -2, axis=1)) / 2], axis=1).reshape(-1, 3) - P
            r, g, t = tree.hits(P, D, 0.0, 1.0)
            m = (sh[g] != sh[f[r // 6]]) & ((sh[g] == ps[i]) | (sh[g] == ps[j]))
            r, g, t = r[m], g[m], t[m]
            ln = np.linalg.norm(D[r], axis=1)
            X, ok = P[r] + D[r] * t[:, None], (t * ln > eps) & ((1 - t) * ln > eps)
            through = ok.any()
            for c in range(3):             # touching at a face's own border is not cutting in
                a = T[g, c]
                e = T[g, (c + 1) % 3] - a
                ok &= dot(cross(e, X - a), self.N[g]) > eps * np.linalg.norm(e, axis=1)
            found += int(ok.any())
            self.maybe_overlap += int(through and not ok.any())   # only grazing hits: cannot tell
        self.crossing = max(self.crossing, found)
        self.maybe_overlap = max(0, min(self.maybe_overlap, len(pairs) - self.crossing))

    def _tree(self, T=None):
        if self.bvh is None:
            self.bvh = Bvh(self.C[self.F] if T is None else T)
        return self.bvh

    def _nesting(self, T, patch, npatch, closed, pv, sg, lo, hi):
        """How many closed shells contain each closed shell. Points of one shell are tested by ray parity."""
        depth = np.zeros(npatch, np.int64)
        ids = np.nonzero(closed)[0]
        if len(ids) < 2:
            return depth, 0
        if len(ids) > MAX_SHELLS_NESTED:
            self.nested_checked = False
            return depth, 0
        k = max(1, min(8, 4000 // len(ids)))
        order = np.lexsort((-self.face_area, patch))
        st = np.searchsorted(patch[order], ids)
        num = np.searchsorted(patch[order], ids, side="right") - st
        pick = np.concatenate([st + (num - 1) * j // max(k - 1, 1) for j in range(k)])
        who = np.tile(ids, k)
        f = order[pick]
        out = self.N[f] * (sg[f] * np.where(pv[who] < 0, -1, 1))[:, None]
        step = np.maximum(1e-3 * np.sqrt(self.face_area[f]), 4 * self.noise)
        P = T[f].mean(1) - out * step[:, None]          # a little inside its own shell
        votes = {}
        tree = self._tree(T)
        for d in ((0.5377, 0.2113, 0.8161), (-0.3331, 0.7719, -0.5412), (0.117, -0.861, 0.4953)):
            d = np.array(d) / np.linalg.norm(d)
            r, tf, _ = tree.hits(P, np.broadcast_to(d, P.shape))
            q = patch[tf]
            m = closed[q] & (q != who[r])
            u, c = np.unique(r[m] * npatch + q[m], return_counts=True)
            for x in u[c % 2 == 1].tolist():
                votes[x] = votes.get(x, 0) + 1
        inside = {}
        for x, v in votes.items():
            if v >= 2:
                key = (int(who[x // npatch]), x % npatch)
                inside[key] = inside.get(key, 0) + 1
        crossing = set()
        for (i, j), c in inside.items():
            if c == k and (lo[i] >= lo[j]).all() and (hi[i] <= hi[j]).all():
                depth[i] += 1
            else:
                crossing.add((min(i, j), max(i, j)))
        return depth, len(crossing)

    # ---- summary flags
    @property
    def closed(self):
        return len(self.F) > 0 and self.open_edges == 0

    @property
    def solid(self):
        """Closed, all faces outward, nothing doubled. A shell cutting into itself is seen in volume_reliable."""
        return (self.closed and self.flipped == 0 and not self.mobius and self.branch_edges == 0
                and self.duplicates == 0 and self.crossing == 0)

    @property
    def volume_reliable(self):
        """True, False, or None: reliable only if no shell cuts into itself (not examined, or too close to tell)."""
        s = self.self_cross
        if not self.solid or s["crossing"]:
            return False
        return True if s["examined"] and not s["possible"] else None

    def near_vertices(self, tol):
        """Pairs of different points closer than tol. -> (pairs, pairs that touch an open edge)"""
        V = np.nonzero(self.used)[0]
        if len(V) < 2 or tol <= 0:
            return 0, 0
        C = self.C[V]
        cell = max(tol, self.diag / (1 << 20))
        g = np.floor(C / cell).astype(np.int64) + 1
        B = 1 << 21
        key = (g[:, 0] * B + g[:, 1]) * B + g[:, 2]
        o = np.argsort(key, kind="stable")
        ks, C = key[o], C[o]
        isopen = np.zeros(self.nv, bool)
        isopen[self.open_vertices] = True
        isopen = isopen[V[o]]
        total = opened = 0
        idx = np.arange(len(V))
        st = np.nonzero(np.r_[True, ks[1:] != ks[:-1]])[0]     # first point and number of points of each cell in use
        num = np.diff(np.r_[st, len(ks)])
        cells, cid = ks[st], np.repeat(np.arange(len(st)), num)
        for dx in (0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if dx == 0 and (dy, dz) < (0, 0):
                        continue
                    same = (dx, dy, dz) == (0, 0, 0)
                    if same:
                        i, lo = idx, idx + 1
                        c = st[cid] + num[cid] - lo
                    else:
                        want = cells + (dx * B + dy) * B + dz
                        to = np.minimum(np.searchsorted(cells, want), len(cells) - 1)
                        i = np.nonzero((cells[to] == want)[cid])[0]
                        lo, c = st[to[cid[i]]], num[to[cid[i]]]
                    k = c > 0
                    i, lo, c = i[k], lo[k], np.minimum(c[k], 64)
                    if len(i) == 0:
                        continue
                    a = np.repeat(i, c)
                    b = np.repeat(lo - np.r_[0, np.cumsum(c)[:-1]], c) + np.arange(len(a))
                    m = np.abs(C[a] - C[b]).max(1) <= tol
                    a, b = a[m], b[m]
                    m = np.linalg.norm(C[a] - C[b], axis=1) <= tol
                    total += int(m.sum())
                    opened += int((isopen[a] & isopen[b] & m).sum())
        return total, opened
