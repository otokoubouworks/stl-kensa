"""Words and layout. Numbers and verdicts come from the result as they are."""
from __future__ import annotations

import html

LANGS = ("ja", "en")
W = {
    "pass": ("合", "PASS"), "fail": ("否", "FAIL"), "unreadable": ("読めない", "UNREADABLE"),
    "ok": ("合", "ok"), "ng": ("否", "NG"), "warn": ("注意", "warn"), "skipped": ("未実施", "skipped"),
    "readable": ("読めるか", "readable"), "closed": ("閉じているか", "watertight"),
    "orientation": ("面の向き", "face orientation"), "duplicate_faces": ("重なった面", "duplicate faces"),
    "degenerate_faces": ("つぶれた面", "zero-area faces"), "near_vertices": ("ほぼ重なった頂点", "nearly equal vertices"),
    "branch_edges": ("枝分かれした辺", "branching edges"), "parts": ("部品の数", "parts"),
    "shell_overlap": ("殻どうしの重なり", "overlapping shells"), "self_overlap": ("自分への食い込み", "shell cutting into itself"), "size": ("外寸", "outer size"),
    "volume": ("体積と表面積", "volume and area"), "unit": ("単位の見立て", "unit guess"),
    "thin_wall": ("薄い壁の見立て", "thin walls (estimate)"), "dimensions": ("寸法の表", "dimension table"),
    "faces_declared": ("ヘッダの面の数", "faces in header"), "faces_read": ("読んだ面の数", "faces read"),
    "trailing_bytes": ("終わりの余りのバイト", "extra bytes at the end"), "notes": ("読む時に補った事", "read in spite of"),
    "dropped": ("うち除いた面", "of these removed"),
    "merged": ("まとめた頂点（この距離以内の点を1つとみなした）", "vertices merged (points this close taken as one)"),
    "merge_mm": ("まとめる距離 mm", "merge distance mm"),
    "open_edges": ("開いた辺", "open edges"), "open_loops": ("穴の輪", "hole outlines"),
    "loops": ("穴の輪の場所", "hole outline positions"), "flipped_faces": ("裏返りの面", "flipped faces"),
    "one_sided": ("表裏の決まらない面", "one-sided surface"),
    "normal_mismatch": ("書かれた法線の食い違い", "written normals that disagree"),
    "count": ("数", "count"), "tolerance_mm": ("この距離以内 mm", "within mm"), "pairs": ("組", "pairs"),
    "pairs_on_open_edges": ("うち開いた辺の上", "of these on open edges"), "bad": ("数", "count"),
    "touching": ("辺だけで接する所", "edges where solids only touch"), "expected": ("求めの数", "expected"),
    "shells": ("殻", "shells"), "cavities": ("空洞", "cavities"), "list": ("大きい順", "largest first"),
    "crossing_pairs": ("食い込む組", "crossing pairs"), "possible_pairs": ("食い込みか接しているか決められない組", "pairs too close to tell"),
    "examined": ("全部調べた", "all examined"),
    "crossing_faces": ("食い込む面の組", "crossing face pairs"),
    "possible_faces": ("食い込みか触れているだけか決められない面の組", "face pairs that cross or only touch"),
    "not_examined": ("いいえ（面が20万枚を超えるか、細長い面が多くて時間がかかりすぎる）", "no (over 200,000 faces, or too slow: many long thin ones)"),
    "if_not_examined": ("体積は、殻が自分に食い込んでいなければ確か（食い込みは調べていません）",
                        "volume is right only if no shell cuts into itself (not examined)"),
    "if_touching": ("体積は、殻が自分に食い込んでいなければ確か（食い込みか触れているだけか決められない所があります）",
                    "volume is right only if no shell cuts into itself (some faces cross or touch, cannot tell)"),
    "x_mm": ("X mm", "X mm"), "y_mm": ("Y mm", "Y mm"), "z_mm": ("Z mm", "Z mm"),
    "min": ("最小の角", "min corner"), "max": ("最大の角", "max corner"),
    "volume_mm3": ("体積 mm3", "volume mm3"), "area_mm2": ("表面積 mm2", "area mm2"),
    "reliable": ("体積は確か", "volume is reliable"), "longest_mm": ("一番長い辺 mm", "longest side mm"),
    "guess": ("見立て", "guess"), "limit_mm": ("この厚み未満 mm", "thinner than mm"), "samples": ("調べた点", "sample points"),
    "share_percent": ("表面の割合 %", "share of surface %"), "share_error_percent": ("割合の誤差 ±%", "share error +/-%"),
    "thinnest_mm": ("一番薄い所 mm", "thinnest found mm"), "at": ("その場所", "at"),
    "items": ("項目", "items"), "failed": ("否の項目", "failed items"),
    "edges": ("辺", "edges"), "length_mm": ("長さ mm", "length mm"), "center": ("中心", "center"), "faces": ("面", "faces"),
    "yes": ("はい", "yes"), "no": ("いいえ", "no"),
    "g_mm": ("mm", "mm"), "g_m": ("m で書いた物かもしれない", "maybe written in metres"),
    "g_inch_or_m": ("インチか cm か m かもしれない", "maybe inches, cm or metres"),
    "g_too_big": ("1m を超える。単位か倍率の誤りかもしれない", "over 1 m; unit or scale may be wrong"),
    "t_file": ("ファイル", "file"), "t_format": ("形式", "format"), "t_bytes": ("大きさ（バイト）", "bytes"),
    "t_failed": ("引っかかった項目", "failed checks"), "t_warned": ("注意の項目", "warnings"), "t_none": ("なし", "none"),
    "t_reason": ("訳", "reason"), "t_check": ("検査", "check"), "t_result": ("合否", "result"), "t_numbers": ("数字", "numbers"),
    "t_item": ("項目", "item"), "t_target": ("求めの値", "target"), "t_range": ("許す範囲", "allowed range"),
    "t_measured": ("実測値", "measured"), "t_diff": ("差", "difference"), "t_note": ("備考", "note"),
    "t_title": ("STL 検査の結果", "STL check result"), "t_dims": ("寸法の合否", "Dimensions"), "t_checks": ("検査", "Checks"),
    "t_settings": ("設定", "settings"),
    "t_limits": ("確かめていない事: 刷った後の寸法・強さ・支えが要るか。",
                 "Not checked: size after printing, strength, need for supports."),
    "min_wall_mm": ("薄い壁の境 mm", "thin wall limit mm"), "parts_expected": ("部品の求めの数", "expected parts"),
    "allow": ("注意に下げた検査", "checks lowered to warnings"), "origin": ("位置の原点", "origin of positions"),
    "rounding_mm": ("丸めの許し mm", "rounding allowance mm"),
    "any": ("問わない", "any"), "corners": ("角の数", "corners"), "across_flats": ("向かい合う平らの間", "across flats"),
    "roundness": ("円からのずれ", "off round"), "height": ("測った高さ", "height"), "axis": ("軸", "axis"),
    "t_line": ("表の行", "table line"), "read_as": ("文字を読み替えた:", "characters read as:"),
    "unit_assumed": ("単位が無いので mm と読んだ", "no unit: read as mm"),
    "varies": ("高さで直径が違う", "diameter varies with height"),
}
REASON = {
    "out_of_tolerance": ("公差の外", "out of tolerance"),
    "volume_unreliable": ("閉じ・向き・重なり・食い込みに問題があり、体積が決まらない", "volume undefined: mesh has defects"),
    "not_measured": ("測れなかった", "not measured"), "no_hole": ("その位置に穴が無い", "no hole at that position"),
    "in_material": ("その位置は中身が詰まっている", "that position is inside material"),
    "few_corners": ("角が8個未満で円と言えない", "fewer than 8 corners, not a circle"),
    "not_round": ("円ではない", "not round"), "gap": ("円の一部が欠けている", "part of the circle is missing"),
}
NOTE = {
    "trailing_bytes": ("最後の面の後ろの余りを捨てた", "extra bytes after the last face (ignored)"),
    "count_ignored": ("ヘッダの面の数が書かれていないので、大きさから数えた", "face count missing in the header (counted from the file size)"),
    "no_solid_line": ("初めの solid の行が無い", "no solid line at the start"),
    "text_before": ("solid の前の文字を飛ばした", "text before the solid line (skipped)"),
    "no_endsolid": ("終わりの endsolid の行が無い（途中で切れた物かもしれない）", "no endsolid line at the end (the file may be cut short)"),
    "end_comments": ("endloop・endfacet の後の文字を飛ばした", "words after endloop or endfacet (skipped)"),
}
ERROR = {
    "not_found": ("ファイルが無い", "file not found"), "not_file": ("ファイルではない", "not a file"),
    "cannot_open": ("開けない（権限など）", "cannot open"),
    "empty": ("中身が空", "file is empty"), "too_short": ("短すぎる（84バイト未満）", "too short (under 84 bytes)"),
    "count_mismatch": ("ヘッダの面の数 {declared} と、大きさから数えた面の数 {by_size}（余り {extra_bytes} バイト）が合わない",
                       "header says {declared} faces, file size holds {by_size} (plus {extra_bytes} bytes)"),
    "ascii_syntax": ("文字形式が崩れている（{face} 番目の面・{line} 行目あたり）", "broken ASCII near face {face}, line {line}"),
    "ascii_comma": ("数の中にカンマ（,）がある（{face} 番目の面・{line} 行目あたり）。小数点をピリオド（.）にして書き出し直してください",
                    "comma inside a number near face {face}, line {line}; export again with a period (.) as the decimal point"),
    "utf16": ("文字コードが UTF-16 の文字形式。UTF-8 か ASCII で保存し直してください", "ASCII STL saved as UTF-16; save it again as UTF-8 or plain ASCII"),
    "ascii_truncated": ("文字形式が途中で切れている（読めた面 {faces}）", "ASCII file ends early ({faces} faces read)"),
    "non_finite": ("数でない座標（NaN・無限大）の面が {bad_faces} 個（最初は {first_face} 番目）",
                   "{bad_faces} faces have NaN or infinite coordinates (first: {first_face})"),
    "no_faces": ("面が0枚", "no faces"), "too_few_faces": ("面が {faces} 枚。立体には4枚以上要る", "{faces} faces; a solid needs at least 4"),
    "internal": ("道具の中の誤り: {kind}", "internal error: {kind}"),
    "table_not_found": ("寸法の表が無い・開けない", "dimension table not found or cannot be opened"),
    "table_syntax": ("寸法の表が読めない: {where}{why}{quote}", "cannot read dimension table: {where}{why}{quote}"),
}
WHAT = {
    "number": ("数が読めない", "bad number"), "unit": ("単位が合わない", "wrong unit"), "range": ("範囲が逆か負", "range reversed or negative"),
    "no_tolerance": ("公差が無い", "tolerance missing"), "tolerance": ("公差が読めない", "bad tolerance"),
    "no_value": ("値が無い", "value missing"), "unknown_item": ("知らない項目", "unknown item"), "axis": ("軸は X・Y・Z", "axis must be X, Y or Z"),
    "position": ("位置は数2つ（高さを足すなら3つ）", "position needs 2 numbers, or 3 with height"),
    "position_not_used": ("この項目に軸や位置は要らない", "axis/position not used here"), "line": ("行の形が違う", "bad entry"),
    "unknown_field": ("知らない欄", "unknown field"), "no_item": ("項目の名前が無い", "item name missing"), "yaml": ("YAML の崩れ", "YAML error"),
    "origin": ("原点は データ・角・中心", "origin must be data, corner or center"), "no_items": ("項目が無い", "no items"),
    "too_many": ("項目が多すぎる", "too many items"), "csv": ("CSV の崩れ", "CSV error"), "csv_header": ("見出しの行が無い", "header row missing"),
    "csv_columns": ("列が多い", "too many columns"), "too_big": ("大きすぎる", "too big"), "encoding": ("文字コードが読めない", "unknown encoding"),
    "same_item": ("同じ項目が重なっている", "the same item is given more than once"),
    "no_unit": ("単位が無い（mm3・cm3 などを書く）", "unit missing (write mm3, cm3, ...)"),
    "unit_one_side": ("片方の数にだけ単位が有り、どちらとも取れる。両方に書く", "a unit on one number only is ambiguous; write it on both"),
    "tolerance_over": ("公差が値より大きい", "tolerance is larger than the value"),
    "position_twice": ("軸や位置が2か所に書いてある", "axis or position given twice"),
    "yaml_feature": ("YAML の別名（*）と型（!）は使えない", "YAML aliases (*) and tags (!) are not supported"),
    "suffix": ("拡張子は .yaml .yml .csv", "file must be .yaml, .yml or .csv"),
}


class Words:
    def __init__(self, lang):
        self.i = LANGS.index(lang)
        self.sep = ("、", ", ")[self.i]

    def __call__(self, k):
        return W[k][self.i]

    def error(self, e):
        d = dict(e["detail"])
        if "what" in d:
            n, ja = [str(x) for x in d["lines"]], self.i == 0
            d["why"] = WHAT[d["what"]][self.i]
            d["quote"] = "" if not d["text"] else ("「%s」" if ja else ' "%s"') % d["text"]
            d["where"] = "" if not n else "と".join(x + "行目" for x in n) + ": " if ja else \
                "line%s %s: " % ("s" if len(n) > 1 else "", " and ".join(n))
        return ERROR[e["code"]][self.i].format(**d)

    def reason(self, r):
        return REASON[r][self.i] if r else ""


def num(v):
    if isinstance(v, float):
        return "%.9g" % v
    return str(v)


def _val(w, k, v):
    if v is None:
        return w("any") if k in ("expected", "parts_expected") else "-"
    if isinstance(v, bool):
        return w("yes" if v else "no")
    if k == "guess":
        return w("g_" + v)
    if k == "notes":
        return " / ".join(NOTE[x][w.i] for x in v) or w("t_none")
    if isinstance(v, list):
        if k in ("loops", "list"):
            return " ".join("[%s]" % ", ".join("%s %s" % (w(a), _val(w, a, b)) for a, b in x.items()) for x in v) or "-"
        return "(%s)" % ", ".join(num(x) for x in v) if v else "-"
    return num(v)


def _unsure(res):
    """Words for a volume that holds only if no shell cuts into itself; None if it is settled."""
    v = res["checks"]["volume"]
    if v["volume_mm3"] is None or v["reliable"] is not None:
        return None
    return "if_touching" if res["checks"]["self_overlap"]["examined"] else "if_not_examined"


def check_rows(res, w):
    out = []
    for name, c in res["checks"].items():
        show = {k: "%s %s" % (w(k), _val(w, k, v)) for k, v in c.items() if k != "status"}
        if name == "self_overlap" and c["examined"] is False:
            show["examined"] = "%s %s" % (w("examined"), w("not_examined"))
        if name == "volume" and _unsure(res):
            show["reliable"] = w(_unsure(res))
        nums = w.sep.join(show.values())
        out.append((w(name), w(c["status"]), nums))
    return out


def dim_rows(res, w):
    out = []
    for d in res["dimensions"]:
        lo = "" if d["low"] is None else num(d["low"])
        hi = "" if d["high"] is None else num(d["high"])
        note = [w.reason(d["reason"])] if d["reason"] else []
        if d["kind"] == "hole_diameter":
            note += ["%s %s" % (w(k), _val(w, k, d[k])) for k in ("axis", "at", "height", "corners", "across_flats", "center",
                                                                  "roundness") if d[k] is not None]
            if d["min_diameter"] is not None and d["max_diameter"] - d["min_diameter"] > 0.01:
                note.append("%s %s..%s" % (w("varies"), num(d["min_diameter"]), num(d["max_diameter"])))
        if d["read_as"]:
            note.append("%s %s" % (w("read_as"), d["read_as"]))
        if d["unit_assumed"]:
            note.append(w("unit_assumed"))
        if d["kind"] == "volume" and _unsure(res):
            note.append(w(_unsure(res)))
        out.append((d["name"], num(d["line"]), "%s %s" % (num(d["target"]), d["unit"]), "%s .. %s" % (lo, hi),
                    _val(w, "", d["measured"]), _val(w, "", d["diff"]), w(d["status"]), w.sep.join(note)))
    return out


def head_rows(res, w):
    f = res["file"]
    r = [(w("t_result"), w(res["verdict"]))]
    if res["error"]["code"]:
        r.append((w("t_reason"), w.error(res["error"])))
    r += [(w("t_failed"), w.sep.join(w(c) for c in res["failed_checks"]) or w("t_none")),
          (w("t_warned"), w.sep.join(w(c) for c in res["warned_checks"]) or w("t_none")),
          (w("t_file"), f["name"]), (w("t_format"), f["format"] or "-"), (w("t_bytes"), _val(w, "", f["bytes"])),
          ("SHA-256", f["sha256"] or "-"),
          (w("t_settings"), w.sep.join("%s %s" % (w(k), _val(w, k, v)) for k, v in res["settings"].items()))]
    return r


DIM_HEAD = ("t_item", "t_line", "t_target", "t_range", "t_measured", "t_diff", "t_result", "t_note")
CHECK_HEAD = ("t_check", "t_result", "t_numbers")


def text(res, lang):
    w = Words(lang)
    out = ["%s: %s" % (w(res["verdict"]), res["file"]["name"])]
    out += ["  %s: %s" % r for r in head_rows(res, w)[1:4 if res["error"]["code"] else 3]]
    if res["verdict"] != "unreadable":
        out += ["  [%s] %s: %s" % (s, n, v) for n, s, v in check_rows(res, w)]
        for n, no, t, r, m, d, s, note in dim_rows(res, w):
            out.append("  [%s] %s (%s %s): %s %s / %s %s / %s %s%s" % (s, n, w("t_line"), no, w("t_measured"), m, w("t_diff"), d, w("t_range"), r,
                                                              " / " + note if note else ""))
    out.append("  " + w("t_limits"))
    return "\n".join(out) + "\n"


def _md(s):
    s = html.escape(str(s), quote=False).replace("\r", " ").replace("\n", " ")
    for c in "\\|`*_[]":
        s = s.replace(c, "\\" + c)
    return s


def markdown(res, lang):
    w = Words(lang)

    def table(head, rows):
        return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + \
               ["| " + " | ".join(_md(c) for c in r) + " |" for r in rows] + [""]
    out = ["# %s: %s" % (w("t_title"), w(res["verdict"])), ""] + table(("", ""), head_rows(res, w))
    if res["dimensions"]:
        out += ["## " + w("t_dims"), ""] + table([w(h) for h in DIM_HEAD], dim_rows(res, w))
    out += ["## " + w("t_checks"), ""] + table([w(h) for h in CHECK_HEAD], check_rows(res, w))
    out.append(w("t_limits"))
    return "\n".join(out) + "\n"


CSS = ("body{font-family:sans-serif;margin:2em auto;max-width:60em;color:#222}table{border-collapse:collapse;margin:1em 0}"
       "td,th{border:1px solid #999;padding:.3em .6em;text-align:left;vertical-align:top;overflow-wrap:anywhere}")


def html_page(res, lang):
    w, e = Words(lang), html.escape

    def table(head, rows):
        h = "<tr>%s</tr>" % "".join("<th>%s</th>" % e(x) for x in head) if head else ""
        return "<table>%s%s</table>" % (h, "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % e(str(c)) for c in r) + "\n" for r in rows))
    title = "%s: %s" % (w("t_title"), w(res["verdict"]))
    out = ['<!doctype html><html lang="%s"><head><meta charset="utf-8"><title>%s</title><style>%s</style></head><body>' % (lang, e(title), CSS),
           "<h1>%s</h1>" % e(title), table(None, head_rows(res, w))]
    if res["dimensions"]:
        out += ["<h2>%s</h2>" % e(w("t_dims")), table([w(h) for h in DIM_HEAD], dim_rows(res, w))]
    out += ["<h2>%s</h2>" % e(w("t_checks")), table([w(h) for h in CHECK_HEAD], check_rows(res, w)),
            "<p>%s</p></body></html>" % e(w("t_limits"))]
    return "\n".join(out) + "\n"
