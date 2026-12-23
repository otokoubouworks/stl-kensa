import json
import pytest
from conftest import MIHON
from hyou_kuzure import KUZURE, YOMIKAE
from stl_kensa import cli
HAKO = str(MIHON / "ok/01_chokuhoutai.stl")

@pytest.mark.parametrize("k", KUZURE, ids=[str(i) for i in range(1, len(KUZURE) + 1)])
def test_kuzure(k, tmp_path, capsys):
    _, _, suf, naka, gyou, what = k
    f = tmp_path / ("t" + suf); f.write_text(naka, encoding="utf-8"); j = tmp_path / "a.json"
    for lang, kata in (("ja", "%d行目"), ("en", "%d")):
        assert cli.main([HAKO, "--table", str(f), "--json", str(j), "--lang", lang]) == 2
        e = json.loads(j.read_text(encoding="utf-8"))["error"]; o = capsys.readouterr().out.splitlines()
        assert e["code"] == "table_syntax" and (e["detail"]["what"], e["detail"]["lines"]) == (what, gyou)
        assert o[0].startswith(("読めない", "UNREADABLE")) and all(kata % n in o[1] for n in gyou)

@pytest.mark.parametrize("na,suf,naka,rc,kotoba", YOMIKAE)
def test_yomikae(na, suf, naka, rc, kotoba, tmp_path, capsys):
    f = tmp_path / ("t" + suf); f.write_text(naka, encoding="utf-8")
    assert cli.main([HAKO, "--table", str(f), "--report", str(tmp_path / "r.md")]) == rc
    assert kotoba in capsys.readouterr().out and kotoba in (tmp_path / "r.md").read_text(encoding="utf-8").replace("\\", "")

def test_onaji_ana_dewa_nai():
    """位置か高さの違う穴は、重なりではない"""
    from stl_kensa.table import read_table
    s = "- 穴の直径@Z(1,2)=6±0.1\n- 穴の直径@Z(1,3)=6±0.1\n- 穴の直径@X(1,2)=6±0.1\n- 穴の直径@Z(1,2,5)=6±0.1\n"
    assert [i["line"] for i in read_table(s.encode(), ".yaml")[0]] == [1, 2, 3, 4]
    from stl_kensa.errors import KensaError
    with pytest.raises(KensaError) as e: read_table((s + "- 穴の直径@z( 1.0 , 2 )=8±0.1\n").encode(), ".yaml")
    assert e.value.detail["lines"] == [1, 5]
