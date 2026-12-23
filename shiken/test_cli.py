import json, os, re, shutil, subprocess, sys
from pathlib import Path, PurePosixPath, PureWindowsPath
import pytest
from conftest import MIHON, SEIKAI
from stl_kensa import cli, report

KATA = [["ok/01_chokuhoutai.stl"], ["ok/07_anaakiita.stl", "--table", "hyou/2_anaakiita.yaml"], ["ok/01_chokuhoutai.stl", "--table", "hyou/5_hazure.yaml"],
        ["ng/02_ana_3tsu.stl"], ["ng/13_hanareta_kara.stl"], ["ng/17_men_no_kazu_chigai.stl"], ["ng/19_moji_kuzure.stl"], ["nai.stl"]]
KATA_C = [["chuui/03_zure_komakai.stl"], ["chuui/04_kyu_no_kyoku.stl"], ["chuui/05_owari_ni_amari.stl"], ["chuui/06_endsolid_nashi.stl"]]
def yaru(a, *t): return cli.main([str(MIHON / x) if "/" in x or x.endswith(".stl") else x for x in a] + [str(x) for x in t])
def kagi(x):
    """鍵の木。長さの変わる並び（穴の輪・部品・寸法の項目・誤りの細かい中身）の中は、別に見る"""
    if isinstance(x, dict): return {k: ("*" if k in ("detail", "loops", "list", "dimensions") or isinstance(v, list) else kagi(v)) for k, v in x.items()}
    return "*"
def suuji(x):
    if isinstance(x, dict):
        for k, v in x.items():
            if k not in ("version", "schema", "exit_code"): yield from suuji(v)
    elif isinstance(x, list):
        for v in x: yield from suuji(v)
    elif isinstance(x, (int, float)) and not isinstance(x, bool): yield report.num(x)

def test_owari_no_bangou(capsys):
    assert [yaru(k) for k in KATA] == [0, 0, 1, 1, 1, 2, 2, 2]

def test_json_no_kagi_to_kurikaeshi(tmp_path):
    ki = []
    for i, k in enumerate(KATA + KATA_C):
        a, b = tmp_path / f"{i}a.json", tmp_path / f"{i}b.json"
        yaru(k, "--json", a, "--lang", "ja"); yaru(k, "--json", b, "--lang", "en")
        assert a.read_bytes() == b.read_bytes()
        r = json.loads(a.read_text(encoding="utf-8")); ki.append(kagi(r))
        assert all(set(d) == {"name", "line", "read_as", "unit_assumed", "kind", "axis", "at", "height", "unit", "target", "low", "high", "measured", "diff", "status", "reason",
                              "corners", "across_flats", "center", "roundness", "min_diameter", "max_diameter"} for d in r["dimensions"])
    assert all(k == ki[0] for k in ki)

@pytest.mark.parametrize("saki", [".md", ".html"])
@pytest.mark.parametrize("lang", ["ja", "en"])
def test_houkoku_ni_zenbu(tmp_path, saki, lang):
    w = report.Words(lang)
    for k in KATA[:-1] + KATA_C:
        j, p = tmp_path / "a.json", tmp_path / ("a" + saki); yaru(k, "--json", j, "--report", p, "--lang", lang)
        r = json.loads(j.read_text(encoding="utf-8")); t = p.read_text(encoding="utf-8").replace("\\", "")
        assert w(r["verdict"]) in t.splitlines()[0 if saki == ".md" else 1]
        for c in r["failed_checks"] + r["warned_checks"]: assert w(c) in t
        for d in r["dimensions"]:
            assert d["name"] in t
            d.pop("min_diameter"); d.pop("max_diameter")      # 高さで変わる時だけ載せる
        r["error"]["detail"].pop("extra_bytes", None)
        nai = [n for n in suuji(r) if not re.search(r"(?<![\d.])" + re.escape(n) + r"(?![\d])", t)]
        assert not nai, (k, nai)

def test_windows_no_path():
    s = PureWindowsPath(r"C:\Users\見本 フォルダ\図 面\部品 1.STL"); j, m = cli.output_paths(s, PureWindowsPath(r"D:\出力 先"))
    assert (str(j), str(m)) == (r"D:\出力 先\部品 1.kensa.json", r"D:\出力 先\部品 1.kensa.md")
    j, _ = cli.output_paths(PureWindowsPath(r"\\server\共有\a.b.stl"), PureWindowsPath(".")); assert str(j) == "a.b.kensa.json"
    j, _ = cli.output_paths(PurePosixPath("/a/部品 2.stl"), PurePosixPath("/b")); assert str(j) == "/b/部品 2.kensa.json"
    assert cli.clean_path('C:\\my dir"') == "C:\\my dir" and cli.clean_path(r"C:\a b\c.stl") == r"C:\a b\c.stl"

@pytest.mark.parametrize("na", ["部品 1 (最終).stl", "ａ　全角.STL", "back\\slash 名.stl", "x|y*_`<b>.stl", "é🙂.stl"])
def test_na_no_iroiro(tmp_path, na, capsys):
    if os.name == "nt" and set(na) & set('\\|*<>'): pytest.skip("Windows で使えない名前")
    d = tmp_path / "空白 と 日本語"; d.mkdir(); shutil.copy(MIHON / "ok/01_chokuhoutai.stl", d / na); shutil.copy(MIHON / "hyou/1_chokuhoutai.yaml", d / "表 1.yaml")
    assert cli.main([str(d / na), "--table", str(d / "表 1.yaml"), "--out", str(d / "出力 先")]) == 0
    f = d / "出力 先" / (na[:-4] + ".kensa.json"); assert json.loads(f.read_text(encoding="utf-8"))["file"]["name"] == na
    cli.main([str(d / na), "--report", str(d / "r.html")]); assert "<b>" not in (d / "r.html").read_text(encoding="utf-8")

def test_moto_wo_kesanai(tmp_path):
    f = tmp_path / "a.json"; shutil.copy(MIHON / "ok/01_chokuhoutai.stl", f)
    with pytest.raises(SystemExit) as e: cli.main([str(f), "--json", str(f)])
    assert e.value.code == 2 and f.stat().st_size == 684

def test_yurusu(capsys):
    assert yaru(["ng/15_tani_m.stl", "--allow", "unit"]) == 0 and yaru(["ng/13_hanareta_kara.stl", "--parts", "2"]) == 0
    assert yaru(["ng/13_hanareta_kara.stl", "--parts", "any"]) == 0 and yaru(["ng/13_hanareta_kara.stl", "--parts", "3"]) == 1

@pytest.mark.parametrize("enc", ["cp932", "ascii", "utf-8"])
def test_console_no_moji(enc):
    """日本語を出せない画面でも止まらない"""
    env = dict(os.environ, PYTHONIOENCODING=enc, PYTHONPATH=str(Path(cli.__file__).parent.parent))
    r = subprocess.run([sys.executable, "-m", "stl_kensa", str(MIHON / "ok/01_chokuhoutai.stl")], env=env, capture_output=True)
    assert r.returncode == 0 and not r.stderr
