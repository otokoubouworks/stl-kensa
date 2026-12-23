"""見本を作る。検査の道具（stl_kensa）は一切読み込まない。正解の値は式で別に計算する。
使い方: python shiken/mihon_tsukuru.py 書く場所"""
import json, math, struct, sys
from pathlib import Path
import numpy as np

pi = math.pi


# ---------- 書き出し ----------
def houkou(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); l = np.linalg.norm(n, axis=1)
    return n / np.where(l == 0, 1, l)[:, None]

def binary(T, n_kazu=None, header=b"mihon"):
    T = np.asarray(T, "<f4"); a = np.zeros(len(T), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    with np.errstate(invalid="ignore"): a["n"] = houkou(T.astype(float))
    a["v"] = T
    return header.ljust(80, b"\0") + struct.pack("<I", len(T) if n_kazu is None else n_kazu) + a.tobytes()

def moji(T, name="mihon"):
    T = np.asarray(T, "<f4"); N = houkou(T.astype(float)); o = ["solid " + name]
    g = lambda p: " ".join("%.9g" % float(x) for x in p)
    for t, n in zip(T, N):
        o += ["  facet normal " + g(n), "    outer loop"] + ["      vertex " + g(p) for p in t] + ["    endloop", "  endfacet"]
    return ("\n".join(o + ["endsolid " + name]) + "\n").encode()


# ---------- 形 ----------
def hako(lo, hi):
    (a, b, c), (d, e, f) = lo, hi
    p = np.array([(x, y, z) for z in (c, f) for y in (b, e) for x in (a, d)], float)
    q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return np.array([p[[i, j, k]] for (i, j, k, l) in q for (i, j, k) in ((i, j, k), (i, k, l))])

def wa(r, n, cx=0.0, cy=0.0):
    t = 2 * pi * np.arange(n) / n
    return np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]

def _z(P, z): return np.c_[P, np.full(len(P), z)]

def obi(A, B):
    """同じ数の点の輪 A（下）と B（上）の間の側面。輪は反時計回りで、外向き"""
    A2, B2 = np.roll(A, -1, 0), np.roll(B, -1, 0)
    return np.concatenate([np.stack([A, A2, B2], 1), np.stack([A, B2, B], 1)])

def futa(P, c, ue):
    """輪 P と中心の点 c のふた"""
    Q = np.roll(P, -1, 0); C = np.broadcast_to(c, P.shape)
    return np.stack([C, P, Q] if ue else [C, Q, P], 1)

def kaiten(prof, n):
    """(r, z) の折れ線を z 軸で n 角に回す。先頭と末尾は軸の上（r=0）"""
    T = []
    for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
        if r0 == 0: T.append(futa(_z(wa(r1, n), z1), np.array([0, 0, z0]), z1 < z0))
        elif r1 == 0: T.append(futa(_z(wa(r0, n), z0), np.array([0, 0, z1]), z1 >= z0))
        else: T.append(obi(_z(wa(r0, n), z0), _z(wa(r1, n), z1)))
    return np.concatenate(T)

def chain(soto, ana):
    """外の輪と穴の輪（どちらも反時計回り）の間を三角で埋める（2次元）"""
    c = ana.mean(0); hodoku = lambda P: np.unwrap(np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0]))
    A = hodoku(np.r_[soto, soto[:1]]); g = np.arctan2(ana[:, 1] - c[1], ana[:, 0] - c[0])
    h = np.roll(ana, -int(np.argmin(np.abs((g - A[0] + pi) % (2 * pi) - pi))), 0); s = soto
    B = hodoku(np.r_[h, h[:1]]); B += 2 * pi * round((A[0] - B[0]) / (2 * pi))
    i = j = 0; out = []
    while i < len(s) or j < len(h):
        S, H = s[i % len(s)], h[j % len(h)]
        # 外の辺の真ん中の角度まで穴の点を進めてから、外の点を進める
        if i < len(s) and (j == len(h) or B[j] >= (A[i] + A[i + 1]) / 2): out.append((S, s[(i + 1) % len(s)], H)); i += 1
        else: out.append((S, h[(j + 1) % len(h)], H)); j += 1
    out = np.array(out); x = out[:, 1] - out[:, 0]; y = out[:, 2] - out[:, 0]
    S2 = x[:, 0] * y[:, 1] - x[:, 1] * y[:, 0]
    assert (S2 > 0).all(), "三角が裏返った"
    return out

def ana_ita(masu, H):
    """X に並ぶ区画 (x0, x1, y0, y1, 穴の輪) を貼り合わせた、貫通穴つきの板"""
    T = []; m = len(masu)
    for k, (x0, x1, y0, y1, ana) in enumerate(masu):
        s = np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float); P = chain(s, ana)
        for z, ue in ((0.0, False), (H, True)):
            q = np.dstack([P, np.full(P.shape[:2], z)]); T.append(q if ue else q[:, ::-1])
        T.append(obi(_z(ana, 0.0), _z(ana, H))[:, ::-1])
        kabe = [(s[0], s[1]), (s[2], s[3])] + ([(s[3], s[0])] if k == 0 else []) + ([(s[1], s[2])] if k == m - 1 else [])
        for a, b in kabe:
            a0, b0, a1, b1 = (*a, 0.0), (*b, 0.0), (*a, H), (*b, H); T.append(np.array([(a0, b0, b1), (a0, b1, a1)], float))
    return np.concatenate(T)

def oshidashi(P, sankaku, H):
    """多角形 P（反時計回り）を H だけ押し出す"""
    P = np.asarray(P, float); T = [np.array([_z(P, z)[list(t if ue else t[::-1])] for t in sankaku]) for z, ue in ((0.0, False), (H, True))]
    return np.concatenate(T + [obi(_z(P, 0.0), _z(P, H))])

def torus(R, r, n, m):
    T = []
    t = 2 * pi * np.arange(m) / m; rr = R + r * np.cos(t); zz = r * np.sin(t)
    for i in range(m):
        k = (i + 1) % m; T.append(obi(_z(wa(rr[i], n), zz[i]), _z(wa(rr[k], n), zz[k])))
    return np.concatenate(T), list(zip(rr, zz))


# ---------- 式の値（多角形のまま。粗さの分は「理想」との差） ----------
def takaku(r, n): return n / 2 * r * r * math.sin(2 * pi / n)
def sui(prof, n):
    """n 角の輪が z とともに直線で変わる立体の体積（角錐台の和）"""
    k = n / 2 * math.sin(2 * pi / n)
    return sum(k * (a * a + a * b + b * b) / 3 * (w - z) for (a, z), (b, w) in zip(prof[:-1], prof[1:]))

def tadashii():
    """10 の形 → (名前, 三角, 外寸, 体積（多角形の式）, 体積（理想の形）, 薄い所の見込み)"""
    o = []
    o.append(("chokuhoutai", hako((0, 0, 0), (40, 30, 20)), (40, 30, 20), 24000.0, 24000.0))
    o.append(("enchu", kaiten([(0, 0), (10, 0), (10, 25), (0, 25)], 128), (20, 20, 25), takaku(10, 128) * 25, pi * 2500))
    m = 48; pr = [(15 * math.sin(pi * i / m), -15 * math.cos(pi * i / m)) for i in range(m + 1)]; pr[0] = (0, -15.0); pr[-1] = (0, 15.0)
    o.append(("kyu", kaiten(pr, 96), (30, 30, 30), sui(pr, 96), 4 / 3 * pi * 15 ** 3))
    ita = ana_ita([(-20, 0, -15, 15, wa(3, 64, -10, 0)), (0, 25, -15, 15, wa(5, 96, 12, 2))], 5.0)
    o.append(("anaakiita", ita, (45, 30, 5), (45 * 30 - takaku(3, 64) - takaku(5, 96)) * 5, (45 * 30 - pi * 34) * 5))
    L = [(0, 0), (40, 0), (40, 5), (5, 5), (5, 30), (0, 30)]
    o.append(("Lji", oshidashi(L, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], 20.0), (40, 30, 20), (200 + 125) * 20.0, 6500.0))
    hollow = np.concatenate([hako((-10, -10, -10), (10, 10, 10)), hako((-6, -6, -6), (6, 6, 6))[:, ::-1]])
    o.append(("kudou_hako", hollow, (20, 20, 20), 8000.0 - 1728.0, 8000.0 - 1728.0))
    pr = [(0, 0), (12, 0), (4, 18), (0, 18)]
    o.append(("ensuidai", kaiten(pr, 72), (24, 24, 18), sui(pr[1:3], 72), pi * 18 / 3 * (144 + 48 + 16)))
    T, w = torus(20, 6, 120, 48); v = 0.0
    k = 120 / 2 * math.sin(2 * pi / 120)
    for (a, z), (b, q) in zip(w, w[1:] + w[:1]): v += k * (a * a + a * b + b * b) / 3 * (q - z)
    o.append(("doonatsu", T, (52, 52, 12), abs(v), 2 * pi ** 2 * 20 * 36))
    a, b = wa(9, 100), wa(6, 100); H = 30.0
    kuda = np.concatenate([obi(_z(a, 0), _z(a, H)), obi(_z(b, 0), _z(b, H))[:, ::-1], obi(_z(b, H), _z(a, H))[:, ::-1], obi(_z(b, 0), _z(a, 0))])
    o.append(("kuda", kuda, (18, 18, 30), (takaku(9, 100) - takaku(6, 100)) * H, pi * 45 * H))
    r = 10.0; P = wa(r, 6)
    o.append(("rokkaku", oshidashi(P, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], 8.0), (20, r * math.sqrt(3), 8), takaku(r, 6) * 8, takaku(r, 6) * 8))
    return o

ANA = [(3.0, 16), (5.0, 24), (8.0, 36), (12.0, 64), (20.0, 200)]      # 直径と面の数
def ana_mihon():
    o = []
    for i, (d, n) in enumerate(ANA):
        w = d / 2 + 5; c = (3.0, -2.0); T = ana_ita([(c[0] - w, c[0] + w, c[1] - w, c[1] + w, wa(d / 2, n, *c))], 6.0)
        # 1枚目は Z、2枚目は X、3枚目は Y の向き…と、軸も変える（座標を回すだけなので向きは保たれる）
        ax = "ZXY"[i % 3]; T = {"Z": T, "X": T[:, :, [2, 0, 1]], "Y": T[:, :, [1, 2, 0]]}[ax]
        # 残る2軸を X,Y,Z の順に並べた位置
        o.append(("ana_d%g_n%d" % (d, n), T, d, n, ax, list(c) if ax != "Y" else [c[1], c[0]]))
    return o

def koware():
    """20 種 → (名前, 中身, 引っかかるはずの検査, 数字の正解)。正解は作り方から手で決めた"""
    o = []; B = hako((0, 0, 0), (40, 30, 20)); add = lambda *a: o.append(a); cl = "closed"
    kyu = {t[0]: t[1] for t in tadashii()}["kyu"]; kuda = {t[0]: t[1] for t in tadashii()}["kuda"]
    add("01_men_1mai_nuke", binary(B[1:]), [cl], {"closed.open_edges": 3, "closed.open_loops": 1})
    # 離れた3枚（辺も頂点も共有しない）を抜く
    v = set(); nuki = []
    for i in range(len(kyu)):
        s = {tuple(p) for p in kyu[i].astype("f4")}
        if not (s & v): nuki.append(i); v |= s
        if len(nuki) == 3: break
    add("02_ana_3tsu", moji(np.delete(kyu, nuki, 0)), [cl], {"closed.open_edges": 9, "closed.open_loops": 3})
    add("03_futa_nashi", binary(B[[i for i in range(12) if i not in (2, 3)]]), [cl], {"closed.open_edges": 4, "closed.open_loops": 1})
    F = kyu.copy(); F[100] = F[100, ::-1]
    add("04_uragaeri_1mai", binary(F), ["orientation"], {"orientation.flipped_faces": 1})
    add("05_uragaeri_zenbu", moji(B[:, ::-1]), ["orientation"], {"orientation.flipped_faces": 12})
    F = kyu.copy(); m = F[:, :, 2].mean(1) > 7.5; F[m] = F[m, ::-1]
    add("06_uragaeri_ichibu", binary(F), ["orientation"], {"orientation.flipped_faces": int(m.sum())})
    add("07_kudou_ga_sotomuki", binary(np.concatenate([hako((-10,) * 3, (10,) * 3), hako((-6,) * 3, (6,) * 3)])), ["orientation"], {"orientation.flipped_faces": 12})
    add("08_kasanari_onaji_men", binary(np.concatenate([kyu, kyu[50:55]])), ["duplicate_faces"], {"duplicate_faces.count": 5})
    # 2つの箱が、間の壁を2重に持ったままくっついている
    A = hako((0, 0, 0), (10, 10, 10)); C = hako((10, 0, 0), (20, 10, 10)); k = C[8:10].copy()   # x=10 の壁
    C[8:10] = A[10:12][:, ::-1]                                   # 同じ三角の割り方で、向きだけ逆
    add("09_kasanari_naka_no_kabe", moji(np.concatenate([A, C])), ["duplicate_faces"], {"duplicate_faces.count": 2})
    # つぶれた面を除くと穴が残る物。除いても閉じた形のままの物は「注意」なので chuui() に有る
    a, b, c = B[0]; mid = (a + b) / 2
    add("10_tsubure_nozoku_to_ana", binary(np.concatenate([B[1:], [[a, a, b]]])), [cl, "degenerate_faces"], {"degenerate_faces.count": 1, "closed.open_edges": 3})
    add("11_tsubure_itchokusen_to_ana", binary(np.concatenate([B[1:], [[a, mid, c], [a, b, mid]]])), [cl, "degenerate_faces"], {"degenerate_faces.count": 1, "closed.open_edges": 3})
    # まとめる距離 0.0001mm より大きいずれ
    F = kuda.copy(); F[0, 0] += (0.0002, 0, 0)
    add("12_chouten_no_zure", binary(F), [cl, "near_vertices"], {"near_vertices.pairs_on_open_edges": 1})
    add("13_hanareta_kara", binary(np.concatenate([B, hako((60, 0, 0), (62, 2, 2))])), ["parts"], {"parts.count": 2})
    # 箱の対角に仕切りの壁: 4つの辺が、どれも元の辺の上
    p = lambda x, y, z: (40.0 * x, 30.0 * y, 20.0 * z)
    Bd = B.copy(); st = {frozenset(map(tuple, t)) for t in B}
    d0 = [(p(0, 0, 0), p(1, 1, 0)), (p(0, 0, 1), p(1, 1, 1))]     # 底と天井の対角線は hako の割り方と同じ
    for u, w in d0: assert sum(u in s and w in s for s in st) == 2
    kabe = np.array([(p(0, 0, 0), p(1, 1, 0), p(1, 1, 1)), (p(0, 0, 0), p(1, 1, 1), p(0, 0, 1))])
    add("14_edawakare_shikiri", binary(np.concatenate([Bd, kabe])), ["branch_edges"], {"branch_edges.bad": 4})
    add("15_tani_m", moji(B / 1000), ["unit"], {"unit.guess": "m"})
    add("16_tani_1000bai", binary(B * 1000), ["unit"], {"unit.guess": "too_big"})
    add("17_men_no_kazu_chigai", binary(B, n_kazu=20), ["readable"], {"error.code": "count_mismatch"})
    t = moji(kuda); add("18_moji_tochuu_de_kire", t[:len(t) // 2], ["readable"], {"error.code": "ascii_truncated"})
    add("19_moji_kuzure", moji(B).replace(b"vertex 40 30", b"vertex 4O 30", 1), ["readable"], {"error.code": "ascii_syntax"})
    F = kyu.astype("f4").copy(); F[7, 1, 2] = np.nan
    add("20_nan", binary(F), ["readable"], {"error.code": "non_finite"})
    return o

def chuui():
    """正しい形だが、書き方に傷がある 6 種 → (名前, 中身, 注意になるはずの検査, 数字の正解)。どれも「合」"""
    B = hako((0, 0, 0), (40, 30, 20)); a, b, c = B[0]; mid = (a + b) / 2; T = {t[0]: t[1] for t in tadashii()}; F = T["kuda"].copy(); F[0, 0] += (0.00005, 0, 0)
    n, s = np.array([0, 0, 15.0]), np.array([0, 0, -15.0]); kyoku = np.array([[n, n, (1, 0, 14.0)], [s, (1, 0, -14.0), s]])
    t = "degenerate_faces"; r = "readable"
    return [("01_tsubure_onaji_ten", binary(np.concatenate([B, [[a, a, b]]])), [t], {t + ".count": 1, t + ".dropped": 1}),
            # 辺の途中に点を足した面と、すき間を埋める面積0の面
            ("02_tsubure_itchokusen", binary(np.concatenate([B[1:], [[a, mid, c], [mid, b, c], [a, b, mid]]])), [t, "self_overlap"], {t + ".count": 1}),
            ("03_zure_komakai", binary(F), ["near_vertices"], {"near_vertices.merged": 1, "near_vertices.merge_mm": 0.0001}),
            ("04_kyu_no_kyoku", binary(np.concatenate([T["kyu"], kyoku])), [t], {t + ".count": 2, t + ".dropped": 2}),
            ("05_owari_ni_amari", binary(B) + bytes(16), [r], {r + ".trailing_bytes": 16, r + ".notes": ["trailing_bytes"]}),
            ("06_endsolid_nashi", moji(B).replace(b"endsolid mihon\n", b""), [r], {r + ".notes": ["no_endsolid"]})]

HYOU = {
    "1_chokuhoutai.yaml": """# 外寸と体積。使う見本: ok/01_chokuhoutai.stl
- 外寸X=40±0.2
- 外寸Y=30±0.2
- 外寸Z=20 +0.1/-0.2
- 体積=24cm3±1%
- 部品の数=1
""",
    "2_anaakiita.yaml": """# 穴の直径。使う見本: ok/07_anaakiita.stl
# 位置は、穴の軸ではない2つの軸の座標。原点は データ（STLの座標のまま）・角・中心 から選ぶ
原点: 角
寸法:
  - 穴の直径@Z(10, 15)=6±0.1
  - {項目: 穴の直径, 値: 10, 公差: 0.1, 軸: Z, 位置: [32, 17]}
  - 外寸X=45±0.2
""",
    "3_Lji.csv": "項目,値,公差,軸,位置,高さ\n外寸X,40mm,0.2,,,\n外寸Y,3cm,0.02cm,,,\n体積,6.5cm3,1%,,,\n表面積,34.5cm2,1%,,,\n",
    "4_kuda.csv": "item,value,tol,axis,at,height\nhole,12,0.1,Z,0 0,\nsize_z,30,+0.2/-0.1,,,\nthin share,<=1%,,,,\n",
    "5_hazure.yaml": """# わざと合わない表（否になる見本）。使う見本: ok/01_chokuhoutai.stl
外寸X: 41±0.2
外寸Y: 30±0.2
体積: ">=25cm3"
""",
}
HYOU_AITE = {"1_chokuhoutai.yaml": "chokuhoutai", "2_anaakiita.yaml": "anaakiita", "3_Lji.csv": "Lji", "4_kuda.csv": "kuda", "5_hazure.yaml": "chokuhoutai"}

def main(oki):
    OKI = Path(oki)
    for d in ("ok", "ng", "chuui", "ana", "hyou"): (OKI / d).mkdir(parents=True, exist_ok=True)
    s = {"ok": {}, "ng": {}, "chuui": {}, "ana": {}, "hyou": {}}
    for i, (n, T, ext, v, ri) in enumerate(tadashii()):
        for j, (kata, f) in enumerate((("binary", binary), ("ascii", moji))):
            fn = "%02d_%s.stl" % (2 * i + j + 1, n); (OKI / "ok" / fn).write_bytes(f(T))
            s["ok"][fn] = dict(katachi=n, keishiki=kata, gaisun=ext, taiseki=v, taiseki_risou=ri, men=len(T))
    for n, b, c, k in koware(): (OKI / "ng" / (n + ".stl")).write_bytes(b); s["ng"][n + ".stl"] = dict(kensa=c, suuji=k)
    for n, b, c, k in chuui(): (OKI / "chuui" / (n + ".stl")).write_bytes(b); s["chuui"][n + ".stl"] = dict(kensa=c, suuji=k)
    for n, T, d, m, ax, at in ana_mihon(): (OKI / "ana" / (n + ".stl")).write_bytes(binary(T)); s["ana"][n + ".stl"] = dict(chokkei=d, men=m, jiku=ax, ichi=at)
    for n, t in HYOU.items():
        (OKI / "hyou" / n).write_text(t, encoding="utf-8")
        s["hyou"][n] = [f for f, x in s["ok"].items() if x["katachi"] == HYOU_AITE[n]][0]
    (OKI / "seikai.json").write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return {k: len(v) for k, v in s.items()}

if __name__ == "__main__": print(main(sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)))
