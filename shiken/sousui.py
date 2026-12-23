"""双すい（底が n 角のすい2つを、底で合わせた形）と、食い込むかどうかの正解。
正解は分数の計算で決める。丸めが入らず、検査の道具（stl_kensa）は使わない。"""
from fractions import Fraction
import numpy as np

def kaku(n, g):
    """頂点2つの所はでたらめ。大きさ 1〜300mm・向き・置き場所もでたらめ。STL と同じ float32 に丸める"""
    q = 2 * np.pi * np.arange(n) / n; P = np.c_[10 * np.cos(q), 10 * np.sin(q), 0 * q]
    V = np.r_[P, [g.uniform([-9, -9, -10], [9, 9, 10]), [g.uniform(-3, 3), g.uniform(-3, 3), -8.0]]]
    m = np.linalg.qr(g.normal(size=(3, 3)))[0]; m[:, 0] *= np.sign(np.linalg.det(m))
    V = np.float32(V @ m.T * 10 ** g.uniform(-1, 1.5) + g.uniform(-100, 100, 3))
    F = [(i, (i + 1) % n, n) for i in range(n)] + [((i + 1) % n, i, n + 1) for i in range(n)]
    T = V[np.array(F)]; d = T.astype(float) - T.astype(float).mean((0, 1))
    if np.einsum("ij,ij->i", d[:, 0], np.cross(d[:, 1], d[:, 2])).sum() < 0: F = [f[::-1] for f in F]; T = T[:, ::-1]
    return V, F, T

def _hiku(a, b): return a[0] - b[0], a[1] - b[1], a[2] - b[2]
def _kake(a, b): return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
def _nai(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

def _ataru(p, q, t):
    """線 pq が三角 t に当たるか（ふちも当たりに数える）。同じ平面の上の線は None"""
    n = _kake(_hiku(t[1], t[0]), _hiku(t[2], t[0])); a, b = _nai(_hiku(p, t[0]), n), _nai(_hiku(q, t[0]), n)
    if a == b == 0: return None
    if a * b > 0: return False
    r = a / (a - b); x = tuple(p[i] + (q[i] - p[i]) * r for i in range(3))
    return all(_nai(_kake(_hiku(t[(i + 1) % 3], t[i]), _hiku(x, t[i])), n) >= 0 for i in range(3))

def kuikomu(V, F):
    """面どうしが、共有する角や辺のほかで当たるか。決められない時は None"""
    V = [tuple(Fraction(float(c)) for c in v) for v in V]; o = []
    for i in range(len(F)):
        for j in range(i):
            for a, b in ((F[i], F[j]), (F[j], F[i])):
                kyou = set(a) & set(b)
                if len(kyou) < 2: o += [_ataru(V[a[k]], V[a[k - 1]], [V[c] for c in b]) for k in range(3) if not kyou & {a[k], a[k - 1]}]
    return True if True in o else None if None in o else False

def hanbun_zutsu(n, kazu, tane):
    """食い込む物と食い込まない物を kazu 個ずつ → [(三角, 食い込むか)]"""
    g = np.random.default_rng(tane); o = {True: [], False: []}
    while min(map(len, o.values())) < kazu:
        V, F, T = kaku(n, g); k = kuikomu(V, F)
        if k is not None and len(o[k]) < kazu: o[k].append(T)
    return [(T, k) for k in o for T in o[k]]
