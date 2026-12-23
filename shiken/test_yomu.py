"""壊れたファイルで落ちないか。"""
import struct
import numpy as np
import pytest
import mihon_tsukuru as M
from stl_kensa.inspect import inspect
B = M.hako((0, 0, 0), (40, 30, 20)); BIN, ASC = M.binary(B), M.moji(B)
KAMI = {
    "empty": b"", "too_short": b"\1" * 83, "no_faces": M.binary(B[:0]), "too_few_faces": M.binary(B[:1]),
    "count_mismatch": M.binary(B, n_kazu=20_000_000),          # 1GB と偽るヘッダ
    "ascii_truncated": ASC[:700], "non_finite": M.binary(np.where(B == 40, np.inf, B)),
}
@pytest.mark.parametrize("code", KAMI)
def test_yomenai(code):
    r = inspect("x", KAMI[code]); assert (r["verdict"], r["exit_code"], r["error"]["code"]) == ("unreadable", 2, code)

@pytest.mark.parametrize("d,code", [
    (BIN[:-1], "count_mismatch"), (BIN[:300], "count_mismatch"),
    (b"solid a\nendsolid a\n", "no_faces"), (M.moji(B[:1]), "too_few_faces"),
    (ASC.replace(b"endloop", b"endlop", 1), "ascii_syntax"), (ASC.replace(b"vertex 40 30 0", b"vertex 40 30", 1), "ascii_syntax"),
    (ASC.replace(b"40", b"4_0"), "ascii_syntax"), (ASC.replace(b"40", b"4,0"), "ascii_comma"),
    (ASC.replace(b"40", b"nan"), "non_finite"), (ASC.replace(b"40", b"1e999"), "non_finite"), (ASC.replace(b"40", b"1e300"), "non_finite"),
    (b"hello world\n" * 100, "count_mismatch"), 
    (b"\0" * 84, "no_faces"), (b"\xff" * 200, "count_mismatch"), (b"solid", "ascii_truncated"), (b"endsolid", "ascii_syntax")])
def test_yomenai_2(d, code):
    assert inspect("x", d)["error"]["code"] == code

def test_gyou_no_bangou():
    d = ASC.replace(b"vertex 40 30 20", b"vertex 40 3O 20", 1); g = d[:d.index(b"3O")].count(b"\n") + 1
    e = inspect("x", d)["error"]["detail"]; assert 0 <= g - e["line"] <= 6

@pytest.mark.parametrize("d", [
    ASC.replace(b"\n", b"\r\n"), ASC.replace(b"\n", b"\r"), ASC.upper(), b"\xef\xbb\xbf" + ASC, ASC.replace(b"  ", b"\t"),
    ASC.replace(b"mihon", "部品 facet 1".encode()), ASC.replace(b"mihon", b""), M.binary(B, header=b"solid mihon facet")])
def test_yomeru(d):
    r = inspect("x", d); assert r["verdict"] == "pass" and r["checks"]["volume"]["volume_mm3"] == 24000

def test_futatsu_no_solid():
    r = inspect("x", ASC + M.moji(B + 100, "b"), parts=2); assert r["verdict"] == "pass" and r["checks"]["parts"]["count"] == 2

def test_kire_me(monkeypatch):
    """文字形式を小分けに読む時の切れ目で、値が変わらない"""
    import stl_kensa.reader as R
    d = M.moji({t[0]: t[1] for t in M.tadashii()}["enchu"]); a = R.read_stl(d)
    for n in (300, 1000, 7777):
        monkeypatch.setattr(R, "CHUNK", n); b = R.read_stl(d); assert (a["tri"] == b["tri"]).all() and (a["normals"] == b["normals"]).all()

@pytest.mark.parametrize("tane", range(4))
def test_dekitarame(tane):
    """中身をでたらめに壊した 200 個ずつ。落ちず、合・否・読めない のどれかを返す"""
    from stl_kensa.cli import dump
    from stl_kensa import report
    g = np.random.default_rng(tane)
    moto = [bytearray(BIN), bytearray(ASC), bytearray(M.binary(M.kaiten([(0, 0), (9, 0), (9, 5), (0, 5)], 12)))]
    for i in range(200):
        d = bytearray(moto[i % 3])
        for _ in range(g.integers(1, 6)):
            k = g.integers(0, 4); p = int(g.integers(0 if i % 2 else 84, len(d)))
            if k == 0: d[p] = int(g.integers(0, 256))
            elif k == 1: del d[p:p + int(g.integers(1, 60))]
            elif k == 2: d[p:p] = bytes(d[p:p + 50])
            else: d[p:p + 4] = struct.pack("<f", float(g.choice([1e38, -1e38, 1e-40, 0, 5e4])))
            if len(d) < 90: break
        r = inspect("x", bytes(d)); assert r["exit_code"] in (0, 1, 2)
        dump(r); report.text(r, "ja"); report.html_page(r, "en"); report.markdown(r, "ja")
