"""寸法の表の合否を、公差の内側ぎりぎり・外側ぎりぎりで試す20通り。値は形の式から計算（道具は使わない）。"""
import math
from mihon_tsukuru import takaku
# (見本, 項目, 式の値, 公差, ぎりぎりの幅)。単位は mm, mm2, mm3
MOTO = [
    ("ok/01_chokuhoutai.stl", "外寸X", 40.0, 0.2, 0.001),
    ("ok/04_enchu.stl", "外寸Z", 25.0, 0.1, 0.001),
    ("ok/19_rokkaku.stl", "外寸Y", 10 * math.sqrt(3), 0.05, 0.001),
    ("ok/01_chokuhoutai.stl", "体積", 24000.0, 240.0, 1.0),
    ("ok/03_enchu.stl", "体積", takaku(10, 128) * 25, 78.0, 1.0),
    ("ok/11_kudou_hako.stl", "体積", 6272.0, 62.0, 0.5),
    ("ok/09_Lji.stl", "表面積", 3450.0, 30.0, 0.1),
    ("ana/ana_d3_n16.stl", "穴の直径@Z(3,-2)", 3.0, 0.1, 0.001),
    ("ana/ana_d5_n24.stl", "穴の直径@X(3,-2)", 5.0, 0.1, 0.001),
    ("ana/ana_d8_n36.stl", "穴の直径@Y(-2,3)", 8.0, 0.05, 0.001),
]
def toori():
    """(見本, 表の1行, 正しい合否)。求めの値をずらし、実物が範囲の端のすぐ内と外に来るようにする"""
    o = []
    for i, (f, k, v, t, d) in enumerate(MOTO):
        s = 1 if i % 2 == 0 else -1
        u = {"体積": "mm3", "表面積": "mm2"}.get(k, "")
        o.append((f, "%s=%.9f%s±%g" % (k, v + s * (t - d), u, t), "ok"))
        o.append((f, "%s=%.9f%s±%g" % (k, v + s * (t + d), u, t), "ng"))
    return o
