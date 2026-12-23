import numpy as np, pytest
import mihon_tsukuru as M
from sousui import hanbun_zutsu
from stl_kensa import report
from stl_kensa.inspect import inspect

def mawasu(T, i):
    q = np.linalg.qr(np.random.default_rng(i).normal(size=(3, 3)))[0]; q[:, 0] *= np.sign(np.linalg.det(q))
    return T @ q.T + np.random.default_rng(i + 99).uniform(-50, 50, 3)
def miru(T, **k):
    r = inspect("a.stl", M.binary(T), min_wall=0, **k); return r, r["checks"]["self_overlap"], r["checks"]["volume"]["reliable"], report.text(r, "ja")
def hachi(a, r, n, m):
    """8の字の管。真ん中で自分を突き抜ける"""
    t = 2 * np.pi * np.arange(n) / n; P = np.c_[a * np.sin(t), a * np.sin(t) * np.cos(t), 0 * t]
    d = np.roll(P, -1, 0) - np.roll(P, 1, 0); d /= np.linalg.norm(d, axis=1)[:, None]; u = np.cross([0, 0, 1.0], d); w = np.cross(d, u)
    f = 2 * np.pi * np.arange(m) / m; R = P[:, None] + r * (np.cos(f)[None, :, None] * u[:, None] + np.sin(f)[None, :, None] * w[:, None])
    return np.concatenate([M.obi(R[i], R[(i + 1) % n]) for i in range(n)])

@pytest.mark.parametrize("n,m", [(64, 32), (63, 31), (7, 9), (120, 48)])
@pytest.mark.parametrize("i", [None, 1, 2])
def test_kuikomu_doonatsu(n, m, i):
    T = M.torus(5, 8, n, m)[0]; r, s, v, t = miru(T if i is None else mawasu(T, i))
    assert s["examined"] and s["crossing_faces"] + s["possible_faces"] > 0 and s["status"] == "warn" and "self_overlap" in r["warned_checks"]
    assert v is not True and "体積は確か はい" not in t

@pytest.mark.parametrize("R,r_", [(8, 3), (5, 4.9)])
@pytest.mark.parametrize("i", [None, 1, 2])
def test_kuikomanai_doonatsu(R, r_, i):
    T = M.torus(R, r_, 64, 32)[0]; r, s, v, t = miru(T if i is None else mawasu(T, i))
    assert s["status"] == "ok" and s["examined"] and v is True and "体積は確か はい" in t and r["verdict"] == "pass"

@pytest.mark.parametrize("i", [None, 1, 2, 3])
def test_hachinoji(i):
    T = hachi(20, 2, 200, 16); T = T if i is None else mawasu(T, i)
    r, s, v, t = miru(T); assert s["crossing_faces"] > 0 and v is False and "体積は確か いいえ" in t
    from stl_kensa.table import read_table
    r = miru(T, table=read_table("- 体積=1cm3±99%".encode(), ".yaml")[0])[0]; assert r["dimensions"][0]["reason"] == "volume_unreliable"

def test_ookii_to_iikiranai():
    """20万枚を超える形は調べず、言い切らない"""
    r, s, v, t = miru(M.torus(8, 3, 400, 251)[0])
    assert s == dict(status="skipped", crossing_faces=0, possible_faces=0, at=None, examined=False) and v is None and r["verdict"] == "pass"
    assert "体積は、殻が自分に食い込んでいなければ確か（食い込みは調べていません）" in t and "体積は確か" not in t

@pytest.mark.parametrize("n", [3, 4, 5, 6])
@pytest.mark.parametrize("tane", range(3))
def test_sousui(n, tane):
    """角を1つ共有する面どうしの食い込み。正解は分数の計算（sousui.py）"""
    for T, kui in hanbun_zutsu(n, 8, 100 * n + tane):
        r, s, v, t = miru(T); hai = "体積は確か はい" in t
        assert s["examined"] and hai == (not kui) and (s["status"] == "warn") == kui

def test_kado_wo_osu():
    """箱の角を1つ、反対の面の外まで押し込む"""
    T = M.hako((0, 0, 0), (10, 10, 10)); K = np.where((T == 10).all(2)[..., None], (5.0, 5.0, -4.0), T)
    r, s, v, t = miru(K); assert s["status"] == "warn" and v is not True
    K = np.where((T == 10).all(2)[..., None], (5.0, 5.0, 4.0), T); r, s, v, t = miru(K); assert s["status"] == "ok" and v is True

def hari(n, m):
    """はりねずみ: 頂点ごとに半径がでたらめの球。とがった細長い面ばかりになる"""
    r = np.random.default_rng(3).uniform(1, 40, (m - 1, n)); t = (np.pi * np.arange(1, m) / m)[:, None]; W = M.wa(1, n)
    P = np.concatenate([(r * np.sin(t))[..., None] * W, (r * np.cos(t))[..., None]], 2)
    return np.concatenate([M.futa(P[0], np.array([0, 0, 20.0]), True), M.futa(P[-1], np.array([0, 0, -20.0]), False)] + [M.obi(P[i + 1], P[i]) for i in range(m - 2)])

def test_uchikiri(monkeypatch):
    """手間か時間の上限で打ち切ったら、調べていないと書く"""
    import stl_kensa.selfcross as S
    T = hari(60, 40); r, s, v, t = miru(T); assert s["examined"] and s["status"] == "ok" and v is True
    for na, atai in (("MAX_WORK", 10000), ("MAX_SECONDS", 0.0)):
        with monkeypatch.context() as c:
            c.setattr(S, na, atai); r, s, v, t = miru(T)
        assert s["examined"] is False and v is None and "体積は確か" not in t and "食い込みは調べていません" in t

def test_muri_na_katachi_wa_sugu_yameru(monkeypatch):
    """細長い面ばかりの形は、面どうしを比べ始める前にやめる。大きな面が少し混ざるだけの形は、やめない"""
    import stl_kensa.selfcross as S
    ok = np.concatenate([M.torus(8, 3, 160, 100)[0], M.hako((-100, -100, -50), (100, 100, -49)), M.hako((-100, -100, -60), (100, 100, -59))])
    r, s, v, t = miru(ok, parts=3); assert s["examined"] and v is True
    monkeypatch.setattr(S, "_both_ways", None)
    r, s, v, t = miru(M.kaiten([(0, 0), (10, 0), (10, 25), (0, 25)], 10000)); assert s["examined"] is False and v is None and r["verdict"] == "pass"
