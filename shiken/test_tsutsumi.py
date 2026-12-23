"""配る包みの中身: 見本8個・README・ライセンス"""
import re
import pytest
from conftest import HAKO, MIHON
from stl_kensa import __version__, cli
KOTAE = {"ok/01_chokuhoutai.stl": (0, []), "ok/07_anaakiita.stl": (0, []), "ok/10_Lji.stl": (0, []),
         "ng/01_men_1mai_nuke.stl": (1, ["closed"]), "ng/05_uragaeri_zenbu.stl": (1, ["orientation"]), "ng/17_men_no_kazu_chigai.stl": (2, ["readable"])}
HYOU = {"hyou/2_anaakiita.yaml": "ok/07_anaakiita.stl", "hyou/3_Lji.csv": "ok/10_Lji.stl"}

def test_mihon_wa_8ko():
    assert {p.relative_to(HAKO / "mihon").as_posix() for p in (HAKO / "mihon").rglob("*") if p.is_file()} == set(KOTAE) | set(HYOU)

@pytest.mark.parametrize("f", [*KOTAE, *HYOU])
def test_tsukutta_mono_to_onaji(f):
    assert (HAKO / "mihon" / f).read_bytes() == (MIHON / f).read_bytes()

@pytest.mark.parametrize("f", KOTAE)
def test_gouhi(f):
    r = cli.run(cli.parser().parse_args([str(HAKO / "mihon" / f)])); assert (r["exit_code"], r["failed_checks"]) == KOTAE[f]

@pytest.mark.parametrize("h", HYOU)
def test_hyou(h):
    r = cli.run(cli.parser().parse_args([str(HAKO / "mihon" / HYOU[h]), "--table", str(HAKO / "mihon" / h)]))
    assert r["exit_code"] == 0 and r["dimensions"] and all(d["status"] == "ok" for d in r["dimensions"])

@pytest.mark.parametrize("f", ["README.md", "README.ja.md"])
def test_readme_no_hyou(f, tmp_path):
    """README に載せた表が、そのまま読める"""
    t = (HAKO / f).read_text(encoding="utf-8"); y = tmp_path / "t.yaml"; y.write_text(re.search(r"```yaml\n(.*?)```", t, re.S).group(1), encoding="utf-8")
    r = cli.run(cli.parser().parse_args([str(HAKO / "mihon/ok/01_chokuhoutai.stl"), "--table", str(y)])); assert r["exit_code"] in (0, 1) and len(r["dimensions"]) == 3

def test_ban_to_license():
    assert 'version = "%s"' % __version__ in (HAKO / "pyproject.toml").read_text(encoding="utf-8")
    assert (HAKO / "LICENSE").read_text(encoding="utf-8").startswith("MIT License\n\nCopyright (c) 2026 stl-kensa contributors\n")
