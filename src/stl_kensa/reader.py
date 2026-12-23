"""Read binary and ASCII STL. Anything doubtful raises KensaError instead of guessing.

Small departures from the format that leave no doubt about the faces are read, and named in "notes":
  trailing_bytes   filler after the last face          count_ignored   face count 0 or FFFFFFFF, counted from the size
  no_solid_line    ASCII starting at the first facet   text_before     words before the first solid/facet line
  no_endsolid      the endsolid line is missing        end_comments    words after endloop or endfacet
"""
from __future__ import annotations

import re

import numpy as np

from .errors import KensaError

HEAD = 84          # 80 byte header + uint32 face count
REC = 50           # bytes per binary face
TOK = 21           # tokens per ASCII face
MIN_FACES = 4      # a closed solid needs at least 4 triangles
BIG = 3.4028235e38 # float32 max
CHUNK = 8 << 20
WORDS = {0: b"facet", 1: b"normal", 5: b"outer", 6: b"loop", 7: b"vertex",
         11: b"vertex", 15: b"vertex", 19: b"endloop", 20: b"endfacet"}
NORMAL_AT = (2, 3, 4)
VERTEX_AT = (8, 9, 10, 12, 13, 14, 16, 17, 18)
SOLID_LINE = re.compile(rb"(?m)^[ \t]*(end)?solid(?![^ \t\r\n])[^\r\n]*")
START = re.compile(rb"(?m)^[ \t]*(solid|facet)(?![^ \t\r\n])")
FACE_LINE = re.compile(rb"(?m)^[ \t]*(?:outer|vertex|endloop|endfacet)(?![^ \t\r\n])")
# words after endloop/endfacet, unless the next keyword simply follows on the same line
COMMENT = re.compile(rb"(?m)^([ \t]*(?:endloop|endfacet))[ \t]+(?!(?:endloop|endfacet|facet|solid|endsolid)(?![^ \t\r\n]))[^ \t\r\n][^\r\n]*")
KEYWORD = re.compile(rb"[ \t]*(?:endloop|endfacet|facet|solid|endsolid)(?![^ \t\r\n])")
COMMA = re.compile(rb"[0-9],|,[0-9]")
FILLER = b"\0\x1a \t\r\n"
UNSET = (0, 0xFFFFFFFF)   # face counts left by writers that never came back to fill them in
DT = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def read_stl(data):
    """bytes -> dict(format, declared, normals (n,3), tri (n,3,3), notes, trailing_bytes)"""
    if len(data) == 0:
        raise KensaError("empty")
    n = int.from_bytes(data[80:84], "little") if len(data) >= HEAD else None
    if n is not None and len(data) == HEAD + REC * n:
        out = _binary(data, n)
    else:
        text = data.rstrip(FILLER)
        if _looks_ascii(text):
            out = _ascii(text)
            tail = data[len(text):].strip(b" \t\r\n")
            if tail:
                out["notes"].append("trailing_bytes")
                out["trailing_bytes"] = len(tail)
        elif _is_utf16(data):
            raise KensaError("utf16", format="ascii")
        elif n is None:
            raise KensaError("too_short", bytes=len(data))
        else:
            out = _odd_binary(data, n)
    tri = out["tri"]
    f = len(tri)
    ok = np.abs(tri) <= BIG           # False for NaN and inf as well
    if not ok.all():
        bad = np.nonzero(~ok.all(axis=(1, 2)))[0]
        raise KensaError("non_finite", format=out["format"], declared=out["declared"], faces=f,
                         bad_faces=len(bad), first_face=int(bad[0]) + 1)
    if f == 0:
        raise KensaError("no_faces", format=out["format"], declared=out["declared"], faces=0)
    if f < MIN_FACES:
        raise KensaError("too_few_faces", format=out["format"], declared=out["declared"], faces=f)
    return out


def _odd_binary(data, n):
    """The size does not fit the face count. Read it only if one reading is possible."""
    whole, extra = divmod(len(data) - HEAD, REC)
    end = HEAD + REC * n
    # A few bytes, or nothing but filler. Whole records of something else could be faces: other programs would read them.
    if end < len(data) and (len(data) - end < REC and n or not data[end:].strip(FILLER)):
        out = _binary(data, n)
        out.update(notes=["trailing_bytes"], trailing_bytes=len(data) - end)
        return out
    if n in UNSET and extra == 0 and whole:
        out = _binary(data, whole)
        out.update(declared=n, notes=["count_ignored"])
        return out
    raise KensaError("count_mismatch", format="binary", declared=n, by_size=whole, extra_bytes=extra)


def _is_utf16(data):
    head = data[:4096]
    codes = ("utf-16",) if head[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-16-le", "utf-16-be")
    words = [head.decode(c, "ignore").lower().lstrip() for c in codes]
    return any(w.startswith(("solid", "facet")) or "facet normal" in w for w in words)


def _looks_ascii(data):
    head = data[:4096].lower()
    if head.startswith(b"\xef\xbb\xbf"):
        head = head[3:]
    if b"\0" in head:
        return False
    return b"facet" in head or b"endsolid" in head or head.lstrip().startswith(b"solid")


def _binary(data, n):
    a = np.frombuffer(data, dtype=DT, count=n, offset=HEAD)
    return dict(format="binary", declared=n, normals=a["n"].copy(), tri=a["v"].copy(), notes=[], trailing_bytes=0)


def _ascii(data):
    low = data.lower()
    if low.startswith(b"\xef\xbb\xbf"):
        low = low[3:]
    if b"\n" not in low:              # old Mac line ends
        low = low.replace(b"\r", b"\n")
    first = START.search(low)
    if not first or FACE_LINE.search(low, 0, first.start()):      # the front of the file is cut off
        raise KensaError("ascii_syntax", format="ascii", face=0, line=1)
    start = pos = first.start()
    notes = ["text_before"] if low[:start].strip() else []
    headless = first.group(1) == b"facet"
    if headless:
        notes.append("no_solid_line")
    opened, closed, done, comments = int(headless), 0, 0, False
    normals, tris = [], []
    size = len(low)
    while pos < size:
        end = size
        if size - pos > CHUNK:
            cut = low.rfind(b"endfacet", pos, pos + CHUNK)
            if cut >= 0:
                end = cut + 8
                line = low.find(b"\n", end, end + 4096)          # keep a comment with its endfacet
                if line >= 0 and not KEYWORD.match(low, end, line):
                    end = line
        chunk = low[pos:end]
        for m in SOLID_LINE.finditer(chunk):
            if m.group(1):
                closed += 1
            else:
                opened += 1
        toks = SOLID_LINE.sub(b" ", chunk).split()
        whole = len(toks) // TOK
        mark = len(tris)
        good = _faces(toks[:whole * TOK], normals, tris)
        if good is not None or whole * TOK != len(toks):
            plain, found = COMMENT.subn(rb"\1", chunk)
            if found:                     # try again without the words after endloop and endfacet
                del normals[mark:], tris[mark:]
                comments = True
                toks = SOLID_LINE.sub(b" ", plain).split()
                whole = len(toks) // TOK
                good = _faces(toks[:whole * TOK], normals, tris)
        if good is not None:
            _fail(low, start, done + good)
        done += whole
        if whole * TOK != len(toks):
            if end == size and closed < opened:
                raise KensaError("ascii_truncated", format="ascii", faces=done)
            _fail(low, start, done)
        pos = end
    if closed > opened or (closed < opened and done == 0):
        raise KensaError("ascii_truncated", format="ascii", faces=done)
    if closed < opened:                   # every face is whole; if some are missing the mesh is open
        notes.append("no_endsolid")
    if comments:
        notes.append("end_comments")
    e = np.zeros((0, 3))
    return dict(format="ascii", declared=None,
                normals=np.concatenate(normals) if normals else e,
                tri=np.concatenate(tris).reshape(-1, 3, 3) if tris else np.zeros((0, 3, 3)), notes=notes, trailing_bytes=0)


def _faces(toks, normals, tris):
    """Append the faces; return the index of the first bad face, or None."""
    if not toks:
        return None
    ok = all(set(toks[i::TOK]) == {w} for i, w in WORDS.items())
    if ok:
        try:
            v = np.stack([_floats(toks[i::TOK]) for i in VERTEX_AT], axis=1)
            normals.append(np.stack([_normal(toks[i::TOK]) for i in NORMAL_AT], axis=1))
            tris.append(v)
            return None
        except ValueError:
            pass
    for f in range(len(toks) // TOK):
        t = toks[f * TOK:(f + 1) * TOK]
        try:
            if any(t[i] != w for i, w in WORDS.items()):
                return f
            _floats([t[i] for i in VERTEX_AT])
        except ValueError:
            return f
    return 0


def _floats(words):
    if any(b"_" in w for w in words):   # float() would accept 1_0
        raise ValueError
    return np.array(list(map(float, words)), dtype=np.float64)


def _normal(words):
    """The shape does not need the written normals: one that is no number (-nan(ind), -1.#IND) becomes NaN."""
    try:
        return _floats(words)
    except ValueError:
        out = np.full(len(words), np.nan)
        for i, w in enumerate(words):
            try:
                out[i] = _floats([w])[0]
            except ValueError:
                pass
        return out


def _fail(low, start, face):
    """Raise ascii_syntax with the line where face number `face` (0 based) starts."""
    pos = start - 1
    for _ in range(face + 1):
        nxt = re.compile(rb"\bfacet\b").search(low, pos + 1)
        if not nxt:
            break
        pos = nxt.start()
    head = low[:max(pos, 0)]
    line = max(head.count(b"\n"), head.count(b"\r")) + 1
    end = low.find(b"endfacet", max(pos, 0))
    text = low[max(pos, 0):end if end >= 0 else len(low)]
    comma = COMMA.search(text, max(text.find(b"vertex"), 0))
    raise KensaError("ascii_comma" if comma else "ascii_syntax", format="ascii", face=face + 1, line=line)
