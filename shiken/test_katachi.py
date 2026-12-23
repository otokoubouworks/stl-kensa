"""ややこしい形。正解は作り方から決めた。"""
import numpy as np
import pytest
import mihon_tsukuru as M
from stl_kensa.inspect import inspect
from stl_kensa.mesh import weld, components
from stl_kensa.table import read_table
H = M.hako
def q(a, b): return H((a,) * 3, (b,) * 3)
def miru(T, **k): return inspect("x", M.binary(T), **k)
def ana(T, gyou):
    import json
    return miru(T, table=read_table(json.dumps([gyou]).encode(), ".yaml")[0])["dimensions"][0]

def test_irekko():
    r = miru(np.concatenate([q(-20, 20), q(-15, 15)[:, ::-1], q(-10, 10), q(-5, 5)[:, ::-1]]), parts=2)
    assert r["verdict"] == "pass" and r["checks"]["parts"]["cavities"] == 2
    assert r["checks"]["volume"]["volume_mm3"] == 64000 - 27000 + 8000 - 1000

@pytest.mark.parametrize("b", [((10, 10, 10), (20, 20, 20)), ((10, 3, 3), (20, 20, 10)), ((10, 5, 3), (20, 15, 10)), ((10, 10, 0), (20, 20, 10))])
def test_fureru_dake(b):
    r = miru(np.concatenate([q(0, 10), H(*b)]), parts=None)
    assert r["verdict"] == "pass" and r["checks"]["volume"]["reliable"]

@pytest.mark.parametrize("b", [((5, 5, 5), (20, 20, 20)), ((4, 4, -5), (6, 6, 20)), ((9, 2, 1), (20, 7, 8))])
def test_kuikomu(b):
    r = miru(np.concatenate([q(0, 10), H(*b)]), parts=2)
    assert r["failed_checks"] == ["shell_overlap"] and not r["checks"]["volume"]["reliable"]

def test_mobius():
    A = np.array([((20 + w * np.cos(a / 2)) * np.cos(a), (20 + w * np.cos(a / 2)) * np.sin(a), w * np.sin(a / 2))
                  for a in np.linspace(0, 2 * np.pi, 61)[:-1] for w in (-4, 4)]).reshape(60, 2, 3)
    B = np.concatenate([A[1:], A[:1, ::-1]])
    r = miru(np.concatenate([np.stack([A[:, 0], B[:, 0], B[:, 1]], 1), np.stack([A[:, 0], B[:, 1], A[:, 1]], 1)]))
    assert "orientation" in r["failed_checks"] and r["checks"]["orientation"]["one_sided"]

def test_minus_zero():
    T = q(0, 10).astype("f4"); T[::2] = np.where(T[::2] == 0, -0.0, T[::2])
    assert miru(T)["verdict"] == "pass"

@pytest.mark.parametrize("T", [np.zeros((10, 3, 3)), H((0, 0, 0), (40, 30, 0)), np.repeat(q(0, 9)[:1], 9, 0)])
def test_tsubure_kitta(T):
    assert miru(T)["verdict"] == "fail"

def test_men_no_jun_ga_kawattemo():
    T = {t[0]: t[1] for t in M.tadashii()}["anaakiita"]; g = np.random.default_rng(3); p = g.permutation(len(T))
    a, b = miru(T)["checks"], miru(np.roll(T[p], 1, axis=1))["checks"]
    for k in ("closed", "orientation", "size", "duplicate_faces"): assert a[k] == b[k]
    assert abs(a["volume"]["volume_mm3"] / b["volume"]["volume_mm3"] - 1) < 1e-9

@pytest.mark.parametrize("t,share", [(0.4, 100 * 3200 / 3264), (0.6, 100 * 3200 / 3296), (0.8, 0), (1.0, 0)])
def test_usui(t, share):
    c = miru(H((0, 0, 0), (40, 40, t)))["checks"]["thin_wall"]
    assert abs(c["share_percent"] - share) <= c["share_error_percent"] and c["status"] == ("warn" if share else "ok")

@pytest.mark.parametrize("wa,riyuu", [
    (np.array([(-3, -3), (3, -3), (3, 3), (-3, 3)], float), "few_corners"),
    (M.wa(3, 6), "few_corners"),
    (M.wa(3, 48)[:42], None), (M.wa(3, 48)[:36], "gap"),
    (M.wa(3, 48) * (1.2, 1), "not_round")])
def test_maru_de_nai_ana(wa, riyuu):
    T = M.ana_ita([(-10, 10, -10, 10, wa)], 5.0)
    assert ana(T, "穴の直径@Z(0,0)=6±0.1")["reason"] == riyuu

def test_ana_no_ichi():
    T = M.ana_ita([(-10, 10, -10, 10, M.wa(3, 48))], 5.0)
    assert ana(T, "穴の直径@Z(8,8)=6±0.1")["reason"] == "in_material"
    assert ana(T, "穴の直径@Z(50,0)=6±0.1")["reason"] == "no_hole"
    assert ana(T, "穴の直径@Z(1,1,2)=6±0.1")["status"] == "ok"
    assert ana(T, "穴の直径@Z(0,0,99)=6±0.1")["reason"] == "no_hole"

def test_danatsuki_no_ana():
    """下半分 6mm・上半分 10mm の段つき穴"""
    a, b, k, z, o = M.wa(3, 48), M.wa(5, 48), M.wa(12, 48), M._z, M.obi
    T = np.concatenate([o(z(k, 0), z(k, 8)), o(z(a, 0), z(a, 4))[:, ::-1], o(z(a, 4), z(b, 4))[:, ::-1], o(z(b, 4), z(b, 8))[:, ::-1],
                        o(z(b, 8), z(k, 8))[:, ::-1], o(z(a, 0), z(k, 0))])
    assert miru(T)["verdict"] == "pass"
    assert ana(T, "穴の直径@Z(0,0,2)=6±0.05")["status"] == "ok" and ana(T, "穴の直径@Z(0,0,6)=10±0.05")["status"] == "ok"
    d = ana(T, "穴の直径@Z(0,0)=6±0.05"); assert abs(d["min_diameter"] - 6) < 1e-4 and abs(d["max_diameter"] - 10) < 1e-4

def test_components_to_weld():
    """遅いが確かなやり方と比べる"""
    g = np.random.default_rng(5)
    for _ in range(30):
        n = 60; a, b = g.integers(0, n, (2, 45)); lab = list(range(n))
        for _ in range(n):
            for x, y in zip(a, b): lab[x] = lab[y] = min(lab[x], lab[y])
        assert components(n, a.copy(), b.copy()).tolist() == lab
        P = g.integers(0, 3, (80, 3)).astype("f4"); i, r = weld(P)
        assert (P[r][i] == P).all() and len(r) == len({tuple(p) for p in P})
