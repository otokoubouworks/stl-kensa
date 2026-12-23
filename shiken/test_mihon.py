import json
import pytest
from conftest import MIHON, SEIKAI
from kyoukai import toori
from stl_kensa.inspect import inspect
from stl_kensa.table import read_table

def miru(d, f, **k): return inspect(f, (MIHON / d / f).read_bytes(), **k)
def tadoru(r, k):
    for x in k.split("."): r = (r["checks"] if x in r.get("checks", {}) else r)[x]
    return r

@pytest.mark.parametrize("f", SEIKAI["ok"])
def test_ok(f):
    s, r = SEIKAI["ok"][f], miru("ok", f); c = r["checks"]
    assert (r["verdict"], r["exit_code"], r["failed_checks"], r["file"]["format"]) == ("pass", 0, [], s["keishiki"])
    assert c["readable"]["faces_read"] == s["men"]
    for a, v in zip("xyz", s["gaisun"]): assert abs(c["size"][a + "_mm"] - v) <= 0.001
    assert abs(c["volume"]["volume_mm3"] / s["taiseki"] - 1) <= 1e-3

@pytest.mark.parametrize("i", range(10))
def test_binary_to_ascii(i):
    n = sorted(SEIKAI["ok"]); a, b = (miru("ok", f)["checks"] for f in n[2 * i:2 * i + 2])
    for k, x in (("size", "x_mm"), ("size", "y_mm"), ("size", "z_mm"), ("volume", "volume_mm3")):
        assert abs(a[k][x] / b[k][x] - 1) <= 1e-6

@pytest.mark.parametrize("f", SEIKAI["ng"])
def test_ng(f):
    s, r = SEIKAI["ng"][f], miru("ng", f)
    assert r["failed_checks"] == s["kensa"]
    assert (r["verdict"], r["exit_code"]) == (("unreadable", 2) if s["kensa"] == ["readable"] else ("fail", 1))
    for k, v in s["suuji"].items(): assert tadoru(r, k) == v, k

@pytest.mark.parametrize("f", SEIKAI["chuui"])
def test_chuui(f):
    s, r = SEIKAI["chuui"][f], miru("chuui", f)
    assert (r["verdict"], r["exit_code"], r["failed_checks"], r["warned_checks"]) == ("pass", 0, [], s["kensa"]) and r["checks"]["volume"]["reliable"] is not False
    for k, v in s["suuji"].items(): assert tadoru(r, k) == v, k

@pytest.mark.parametrize("f,gyou,machi", toori())
def test_kyoukai(f, gyou, machi):
    items, o = read_table(gyou.encode(), ".csv") if "(" not in gyou else read_table(json.dumps([gyou]).encode(), ".yaml")
    r = inspect(f, (MIHON / f).read_bytes(), items, o)
    assert r["dimensions"][0]["status"] == machi and r["verdict"] == {"ok": "pass", "ng": "fail"}[machi]

@pytest.mark.parametrize("f", SEIKAI["ana"])
def test_ana(f):
    s = SEIKAI["ana"][f]
    t = [{"項目": "穴の直径", "値": s["chokkei"], "公差": 0.05, "軸": s["jiku"], "位置": s["ichi"]}]
    r = inspect(f, (MIHON / "ana" / f).read_bytes(), *read_table(json.dumps(t).encode(), ".yaml"))["dimensions"][0]
    assert r["status"] == "ok" and abs(r["diff"]) <= 0.05 and r["corners"] == s["men"]
    assert all(abs(a - b) < 1e-3 for a, b in zip(r["center"], s["ichi"]))

@pytest.mark.parametrize("f", SEIKAI["hyou"])
def test_hyou_mihon(f):
    p = MIHON / "hyou" / f
    r = miru("ok", SEIKAI["hyou"][f], table=read_table(p.read_bytes(), p.suffix)[0], origin=read_table(p.read_bytes(), p.suffix)[1])
    assert r["verdict"] == ("fail" if f.startswith("5") else "pass")
