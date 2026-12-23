"""いろいろなソフトの書き方の癖。正しい形は「合」（傷は注意に出す）、壊れた形は「合」にしない。"""
import numpy as np
import pytest
import mihon_tsukuru as M
from stl_kensa import report
from stl_kensa.inspect import inspect
from stl_kensa.mesh import close_groups
B = M.hako((0, 0, 0), (40, 30, 20)); BIN, ASC = M.binary(B), M.moji(B); T = {t[0]: t[1] for t in M.tadashii()}
KOWARE = {"nuke": B[1:], "uragaeri": np.concatenate([B[:5], B[5:6, ::-1], B[6:]]), "zenbu_ura": B[:, ::-1], "kasanari": np.concatenate([B, B[:1]])}
YOKU = {"kyu": T["kyu"], "kuda": T["kuda"], "kudou": T["kudou_hako"], "doonatsu": T["doonatsu"]}
def kan(d): return d.replace(b"endloop", b"endloop loop 1").replace(b"endfacet", b"endfacet ; no. 1").replace(b"endsolid mihon", b"endsolid mihon ; end")
def kazu(d, n): return d[:80] + n.to_bytes(4, "little") + d[84:]
def hosen(d, s): return b"\n".join(b"facet normal " + s if x.strip().startswith(b"facet") else x for x in d.split(b"\n"))
# 書き方の癖: (元の形式の書き出し, 変え方, 注意に出るはずの覚え書き)
KUSE = {
    "owari_kaigyou": (M.binary, lambda d: d + b"\n", ["trailing_bytes"]), "owari_0": (M.binary, lambda d: d + bytes(16), ["trailing_bytes"]),
    "owari_4096": (M.binary, lambda d: d + bytes(-len(d) % 4096 + 4096), ["trailing_bytes"]), "owari_moji": (M.binary, lambda d: d + b"made by a program", ["trailing_bytes"]),
    "ran_0": (M.binary, lambda d: kazu(d, 0), ["count_ignored"]), "ran_ffffffff": (M.binary, lambda d: kazu(d, 0xFFFFFFFF), ["count_ignored"]),
    "moji_0": (M.moji, lambda d: d + b"\0", ["trailing_bytes"]), "moji_0_600": (M.moji, lambda d: d + bytes(600), ["trailing_bytes"]), "moji_ctrl_z": (M.moji, lambda d: d + b"\r\n\x1a", ["trailing_bytes"]),
    "endsolid_nashi": (M.moji, lambda d: d.replace(b"endsolid mihon\n", b""), ["no_endsolid"]), "endsolid_nashi_kaigyou_nashi": (M.moji, lambda d: d.replace(b"\nendsolid mihon\n", b""), ["no_endsolid"]),
    "solid_nashi": (M.moji, lambda d: d.replace(b"solid mihon\n", b"", 1), ["no_solid_line"]), "atama_wa_facet": (M.moji, lambda d: d[6:], ["text_before", "no_solid_line"]),
    "atama_no_chuushaku": (M.moji, lambda d: b"# exported by CAD, 12 facets\n; facet file\n" + d, ["text_before"]), "chuushaku": (M.moji, kan, ["end_comments"]),
    "chuushaku_crlf": (M.moji, lambda d: kan(d).replace(b"\n", b"\r\n"), ["end_comments"]), "chuushaku_cr": (M.moji, lambda d: kan(d).replace(b"\n", b"\r"), ["end_comments"]),
    "hosen_ind": (M.moji, lambda d: hosen(d, b"-nan(ind) -nan(ind) -nan(ind)"), []), "hosen_ind_furui": (M.moji, lambda d: hosen(d, b"-1.#IND 1.#QNAN 0"), []),
    "ichigyou": (M.moji, lambda d: d.replace(b"\n", b" ").replace(b"mihon ", b"mihon\n", 1).replace(b"endsolid", b"\nendsolid"), []),
}
@pytest.mark.parametrize("k", KUSE)
def test_yoi_katachi(k):
    kaku, kaeru, oboe = KUSE[k]
    for S in (B, YOKU["kuda"], YOKU["kudou"]):
        moto, r = inspect("x", kaku(S)), inspect("x", kaeru(kaku(S)))
        assert r["verdict"] == "pass" and r["checks"]["readable"]["notes"] == oboe and r["checks"]["readable"]["status"] == ("warn" if oboe else "ok")
        for c in ("size", "volume", "closed", "parts"): assert r["checks"][c] == moto["checks"][c]
        for g in report.LANGS: report.text(r, g)

@pytest.mark.parametrize("k", KUSE)
@pytest.mark.parametrize("w", KOWARE)
def test_kowareta_katachi(k, w):
    assert inspect("x", KUSE[k][1](KUSE[k][0](KOWARE[w])))["verdict"] == "fail"

@pytest.mark.parametrize("d,code", [
    (kazu(BIN, 13), "count_mismatch"), (BIN + BIN[84:134], "count_mismatch"), (kazu(BIN, 11), "count_mismatch"),   # 欄が多い・余りが面かもしれない
    (kazu(BIN, 0) + b"\0", "count_mismatch"), (kazu(BIN[:84] + bytes(100), 0), "no_faces"), (BIN[:-3], "count_mismatch"),
    (ASC.decode().encode("utf-16"), "utf16"), (ASC.decode().encode("utf-16-le"), "utf16"), (ASC.decode().encode("utf-16-be"), "utf16"), (M.moji(T["kyu"]).decode().encode("utf-16"), "utf16"),
    (ASC.replace(b" 40 ", b" 40,000000 "), "ascii_comma"), (ASC.replace(b"40 30 0", b"40, 30, 0", 1), "ascii_comma"),
    (ASC[ASC.index(b"vertex") + 7:], "ascii_syntax"), (ASC[ASC.index(b"endloop"):], "ascii_syntax"),              # 頭が切れている
    (ASC.replace(b"solid mihon\n", b"", 1)[:700], "ascii_truncated"), (kan(ASC)[:700], "ascii_truncated"), (b"solid a\n" + bytes(90), "ascii_truncated"),
    (ASC.replace(b"40 30 0", b"-nan(ind) 30 0", 1), "ascii_syntax")])
def test_yomenai_mama(d, code):
    r = inspect("x", d); assert r["error"]["code"] == code
    for g in report.LANGS: assert "{" not in report.text(r, g)

def test_wake_no_bun():
    """カンマと UTF-16 は、訳の文がその事を言う"""
    a, b = inspect("x", ASC.replace(b"40", b"4,0")), inspect("x", ASC.decode().encode("utf-16"))
    assert "カンマ" in report.text(a, "ja") and "comma" in report.text(a, "en") and "UTF-16" in report.text(b, "ja") and "UTF-16" in report.text(b, "en")

def test_tochuu_de_kire():
    """文字形式を1バイトずつ短くする。最後の面が欠けた物は、どこで切れても「合」にならない。面が全部有れば読み、「注意」を出す"""
    owari = ASC.rindex(b"endfacet") + 8
    for n in range(1, len(ASC)):
        r = inspect("x", ASC[:n], min_wall=0); assert r["verdict"] != "pass" or n >= owari, n
    assert inspect("x", ASC[:owari])["warned_checks"] == ["readable"]

def test_kire_me_to_chuushaku(monkeypatch):
    import stl_kensa.reader as R
    d = kan(M.moji(T["enchu"])); a = R.read_stl(M.moji(T["enchu"]))["tri"]
    for n in (300, 1000, 7777): monkeypatch.setattr(R, "CHUNK", n); assert (R.read_stl(d)["tri"] == a).all()

# ---------- つぶれた面 ----------
def test_tsubure_tooku():
    """つぶれた面だけが遠くに有っても、外寸も丸めの許しも変わらない"""
    a = inspect("x", BIN); r = inspect("x", M.binary(np.concatenate([B, [[(9e6, 0, 0), (9e6, 0, 0), (9e6, 5, 0)]]])))
    assert r["verdict"] == "pass" and r["warned_checks"] == ["degenerate_faces"] and r["checks"]["size"] == a["checks"]["size"] and r["settings"] == a["settings"]

def test_tsubure_hamidashi():
    """元から閉じた形に、面積0の面が余分に乗っている物。その面を除けば閉じる"""
    a, b, c = B[0]; r = inspect("x", M.binary(np.concatenate([B, [[a, b, (a + b) / 2]]])))
    assert r["verdict"] == "pass" and r["warned_checks"] == ["degenerate_faces"] and r["checks"]["degenerate_faces"]["dropped"] == 1 and r["checks"]["volume"]["reliable"]

@pytest.mark.parametrize("w", KOWARE)
def test_tsubure_to_kowareta(w):
    a, b, c = B[0]; S = np.concatenate([KOWARE[w], [[a, a, b], [a, b, (a + b) / 2]]]); assert inspect("x", M.binary(S))["verdict"] == "fail"

# ---------- わずかにずれた頂点 ----------
def zurasu(S, e, tane=0): return S + np.random.default_rng(tane).uniform(-e, e, S.shape)
@pytest.mark.parametrize("e", [1e-7, 1e-6, 1e-5, 2.8e-5])
def test_zure(e):
    for S in (B, *YOKU.values()):
        d = M.binary(zurasu(S, e)); moto, r = inspect("x", M.binary(S), min_wall=0)["checks"], inspect("x", d, min_wall=0); c = r["checks"]["near_vertices"]
        if (np.float32(zurasu(S, e)) == np.float32(S)).all(): continue          # STL の桁に埋もれて、元と同じファイル
        assert r["verdict"] == "pass" and c["merged"] > 0 and c["merge_mm"] == 0.0001 and c["status"] == "warn"
        assert abs(r["checks"]["volume"]["volume_mm3"] / moto["volume"]["volume_mm3"] - 1) < 1e-4 and r["checks"]["parts"]["count"] == moto["parts"]["count"]
        assert "%d" % c["merged"] in report.text(r, "ja") and "0.0001" in report.text(r, "en")

@pytest.mark.parametrize("w", KOWARE)
@pytest.mark.parametrize("e", [1e-7, 1e-5, 2.8e-5])
def test_zure_to_kowareta(w, e):
    assert inspect("x", M.binary(zurasu(KOWARE[w], e)))["verdict"] == "fail"

def test_zure_ga_ookii():
    for z, machi in ((0.00009, "pass"), (0.00012, "fail"), (0.001, "fail")):
        S = B.copy(); S[0, 0, 0] += z; r = inspect("x", M.binary(S)); assert r["verdict"] == machi, z
        assert (r["checks"]["near_vertices"]["merged"] > 0) == (machi == "pass")

def test_tojita_mono_wa_matomenai():
    """閉じている形では、近い点が有ってもまとめない"""
    S = np.concatenate([B, M.hako((40.00003, 0, 0), (50, 10, 10))]); r = inspect("x", M.binary(S), parts=2)
    assert r["checks"]["near_vertices"]["merged"] == 0 and r["checks"]["parts"]["count"] == 2

@pytest.mark.parametrize("s", [1e-6, 1e-4, 1e-3, 1e-2])
def test_chiisai_mono_no_ana(s):
    """とても小さい形では、まとめる距離も小さくする。穴はふさがらない"""
    for S in (YOKU["kyu"][1:], B[1:]): assert "closed" in inspect("x", M.binary(S * s), allow=["unit"])["failed_checks"]

def test_tani_no_genkai():
    """README に書いた限界: cm で書いた物は「合」になり、注意も出ない事が有る。3mm 未満なら注意が出る"""
    a, b = inspect("x", M.binary(B / 10), min_wall=0), inspect("x", M.binary(B / 25.4), min_wall=0)
    assert (a["verdict"], a["warned_checks"], b["verdict"], b["warned_checks"]) == ("pass", [], "pass", ["unit"])

def test_close_groups():
    """遅いが確かなやり方と比べる"""
    g = np.random.default_rng(1); tol = 1e-4
    for i in range(20):
        P = g.uniform(0, [0.0015, 0.01, 5][i % 3], (120, 3)); P = np.concatenate([P, P + g.uniform(-4e-5, 4e-5, P.shape)]); n = len(P); lab = np.arange(n)
        chikai = np.linalg.norm(P[:, None] - P[None], axis=2) <= tol
        while True:
            m = np.array([lab[chikai[j]].min() for j in range(n)])
            if (m == lab).all(): break
            lab = m
        for j in set(lab.tolist()):
            w = lab == j
            if np.linalg.norm(P[w].max(0) - P[w].min(0)) > 2 * tol: lab[w] = np.nonzero(w)[0]
        k = close_groups(P, tol); assert ((k[:, None] == k[None]) == (lab[:, None] == lab[None])).all() and (k[k] == k).all()
