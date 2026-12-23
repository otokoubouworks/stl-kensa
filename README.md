# stl-kensa

Checks an STL file before you print it or hand it to someone: is the mesh closed, and does it have the size you asked for? One command, and line 1 is the verdict: pass, fail or unreadable. It does not repair files. 日本語: [README.ja.md](README.ja.md)

A box with one triangle missing (output shortened):

```text
FAIL: 01_men_1mai_nuke.stl
  failed checks: watertight
  warnings: none
  [NG] watertight: open edges 3, hole outlines 1, hole outline positions [edges 3, length mm 120, center (13.3333333, 20, 0)]
```

- With a small table of dimensions, it also judges size, volume, area and hole diameter against your tolerances.
- In our tests, none of 258 broken files passed, and 351 files written by 19 programs and libraries (Blender, CadQuery, build123d, Gmsh and others) gave no false failure. FreeCAD's own export has not been tried.
- Run only on Windows 11 (64-bit) and Linux, with Python 3.12, so far. Mac, Windows 10 and Python 3.9–3.11 are untested.
- The code was written by an AI (Anthropic Claude). It passed automated tests and a separate AI review. No human has read the code to verify it.

## Usage

Python 3.9 or later. In this folder:

```sh
python3 -m venv .venv
.venv/bin/pip install .
.venv/bin/stl-kensa mihon/ok/01_chokuhoutai.stl --lang en
```

This sample should print `PASS`. `mihon/ng/01_men_1mai_nuke.stl` should print `FAIL`.

### Windows

1. Install "Python Install Manager" from the Microsoft Store (an older Python can stay).
2. Open the folder that contains `pyproject.toml`, type `cmd` in the address bar and press Enter.
3. Type these three lines one at a time (internet needed):

```bat
pymanager exec -V:3.12 -m venv .venv
.venv\Scripts\python -m pip install .
.venv\Scripts\python -m stl_kensa mihon\ng\01_men_1mai_nuke.stl --lang en
```

The sample has a hole, so `FAIL` is the right answer. Type `pymanager`, not `py`: an older Python may already own the `py` command. Options below, such as `--table`, go at the end of line 3. Read `.venv/bin/` as `.venv\Scripts\`.

These three lines were checked on Windows 11. Installing from the Microsoft Store screen was not.

### Dimensions

For dimensions, add `--table table.yaml` (see `--help`):

```yaml
- size_x=40±0.2
- volume=24cm3±1%
- hole@Z(10,20)=6±0.1
```

## Checked

- Readable, closed, face direction
- Duplicate, zero-area, branching faces
- Parts (`--parts N`, default 1), overlaps
- Size, volume, area, your table
- Thin walls (rough)

Warnings only: zero-area faces that leave no hole, gaps up to 0.0001 mm (merged, count shown), small format errors.

## Not checked

- Size after printing, strength, supports
- Units: cm or inch files often pass (warning only under 3 mm). Check size
- Self-overlap: over 200,000 faces, too slow (it says so), in-plane
- Slanted holes

## Known limits

- Large shapes: beyond about 500 mm from the origin, STL number rounding can make a correct shape fail. This also happens to a small shape placed that far away.
- Cut-off ASCII files: a file cut exactly between two parts, or just before an inner cavity, can pass, sometimes without a warning. The part count (`--parts 2`) catches a missing part but not a missing cavity. For a cavity, put the volume in your table; a cavity smaller than the volume tolerance is still missed.
- Of 640 correct but unusually written files, 80 did not pass: decimal commas (20), UTF-16 (10), a face count one too high (10), Fortran `D` exponents (10), and sizes outside the unit rule, longest side under 0.1 mm or over 1 m (30).
- Files of about 100 MB took 14–36 seconds and up to 3 GB of memory on our machine.

## Output

Line 1: verdict. Exit code 0 pass, 1 fail, 2 unreadable. `--out DIR`: JSON, report.

## Tests

```sh
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```

487 tests. On Windows 11, 483 pass, 2 are skipped (file names Windows does not allow) and 2 fail, because the test itself writes its sample tables with Windows line endings; the tool's answers are not affected. The numbers above were measured with 0.2.0; 0.2.1 changes only the version number and the documents.

MIT License. Dependencies: [THIRD_PARTY.md](THIRD_PARTY.md).
