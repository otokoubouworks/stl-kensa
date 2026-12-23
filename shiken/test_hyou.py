import pytest
from stl_kensa.errors import KensaError
from stl_kensa.table import parse_range, read_table

@pytest.mark.parametrize("s,dim,machi", [
    ("40±0.2", 1, (40, 39.8, 40.2)), ("４０±０．２", 1, (40, 39.8, 40.2)), ("40+-0.2mm", 1, (40, 39.8, 40.2)), ("40 +/- 0.2 mm", 1, (40, 39.8, 40.2)),
    ("4cm±0.02", 1, (40, 39.8, 40.2)), ("4cm±0.2mm", 1, (40, 39.8, 40.2)), ("1inch±1%", 1, (25.4, 25.146, 25.654)),
    ("φ6±0.1", 1, (6, 5.9, 6.1)), ("⌀6±0.1", 1, (6, 5.9, 6.1)), ("40+0.2/-0.1", 1, (40, 39.9, 40.2)), ("40-0.1+0.2", 1, (40, 39.9, 40.2)),
    ("40+0.2-0", 1, (40, 40, 40.2)), ("39.8~40.2", 1, (40, 39.8, 40.2)), ("39.8〜40.2", 1, None),
    ("12.5cm3±1%", 3, (12500, 12375, 12625)), ("12.5cm³±1%", 3, (12500, 12375, 12625)), ("12.5㎤±1%", 3, (12500, 12375, 12625)),
    ("12.5ml±0.5ml", 3, (12500, 12000, 13000)), ("<=5", 1, (5, None, 5)), ("≥5mm", 1, (5, 5, None)), ("2", 0, (2, 2, 2)), ("10%±5%", -1, (10, 5, 15))])
def test_yomu(s, dim, machi):
    if machi is None:
        with pytest.raises(KensaError): parse_range(s, None, dim)
    else:
        assert parse_range(s, None, dim) == pytest.approx(machi)

@pytest.mark.parametrize("s,suf,what", [
    ("- 外寸X=40", ".yaml", "no_tolerance"), ("- 外寸X=40mm3±1", ".yaml", "unit"), ("- 外寸Q=40±1", ".yaml", "unknown_item"),
    ("- 体積=12mm±1%", ".yaml", "unit"), ("- 穴の直径=6±0.1", ".yaml", "axis"), ("- 穴の直径@Z=6±0.1", ".yaml", "position"),
    ("- 穴の直径@Z(1)=6±0.1", ".yaml", "position"), ("- 外寸X=四十±1", ".yaml", "number"), ("- 外寸X=40±-1", ".yaml", "range"),
    ("- 外寸X=41~40", ".yaml", "range"), ("- 外寸X=40+1+2", ".yaml", "tolerance"), ("- [1,2]", ".yaml", "line"), ("{", ".yaml", "yaml"),
    ("", ".yaml", "no_items"), ("- {項目: 外寸X, 値: 40, 公さ: 1}", ".yaml", "unknown_field"), ("原点: 右\n外寸X: 4±1", ".yaml", "origin"),
    ("- 外寸X=40±0.2@Z", ".yaml", "number"), ("外寸X,40,0.2", ".csv", "csv_header"), ("項目,値\n外寸X,40±1,9", ".csv", "csv_columns"),
    ("項目,値,公差\n外寸X,40,0.2,", ".txt", "suffix"), ("&a [*a]", ".yaml", "yaml_feature"), ("- 外寸X=1e999±1", ".yaml", "number")])
def test_yomenai(s, suf, what):
    with pytest.raises(KensaError) as e: read_table(s.encode(), suf)
    assert e.value.code == "table_syntax" and e.value.detail["what"] == what

def test_excel_no_csv():
    t = "項目,値,公差,軸,位置,高さ\r\n外寸X,40,0.2,,,\r\n穴の直径,6,0.1,Z,\"10,20\",3\r\n,,,,,\r\n"
    for enc in ("cp932", "utf-8", "utf-8-sig"):
        i, _ = read_table(t.encode(enc), ".CSV"); assert len(i) == 2 and i[1]["at"] == [10, 20] and i[1]["height"] == 3

def test_genten():
    assert read_table("原点: 角\n寸法:\n - 外寸X=4±1".encode(), ".yml")[1] == "corner"
    assert read_table("原点,中心\n項目,値\n外寸X,4±1".encode(), ".csv")[1] == "center"
