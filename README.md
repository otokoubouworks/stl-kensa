# stl-kensa

Checks an STL file before you print it or hand it to someone: is the mesh closed, and does it have the size you asked for? One command, and line 1 is the verdict: pass, fail or unreadable. It does not repair files. 日本語: [README.ja.md](README.ja.md)

## A pass can still hide these (read first)

Line 1 can say `PASS` while the defects below are present. Read line 3, `warnings:`, too. But `warnings: none` does not prove that these defects are absent: some cases give no warning (see the third column).

| Defect | Verdict | Name under `warnings:`, and when it is missing | Shapes we made and ran (no `--parts` given) |
|---|---|---|---|
| A shape that cuts into itself | some pass, some fail | `shell cutting into itself`; missing above 200,000 faces and in some slow cases | 32: 28 pass (all with the warning), 4 fail |
| Parts that cut into each other | some fail, some pass | `branching edges` | 26: 9 pass (all with the warning), 17 fail |
| Faces folded over inside a flat side | some pass, some fail | `shell cutting into itself`; missing above 200,000 faces and in some slow cases | 20: 15 pass (all with the warning), 5 fail |
| Two solids that touch only along an edge | some pass, some fail | `branching edges`; can be missing when you give `--parts` | 9: 8 pass (all with the warning), 1 fails. With `--parts 2` that one passes with no warning |
| Faces of zero thickness (fins, sheets) | some pass, some fail | `branching edges`; missing for a sheet that shares no edge with the body | 100 fins along an edge of a box: 53 pass (all with the warning), 47 fail. 100 sheets floating inside a box: 42 pass (none with a warning), 58 fail |
| A double inner wall, left where two boxes meet face to face | some pass, some fail | `branching edges` | 100: 47 pass (all with the warning), 53 fail |
| Thin walls | pass | `thin walls (estimate)`; can be missing when the thin spot is small for the size of the part | 3 of 0.3–0.5 mm: 3 pass (all with the warning), 0 fail. A fin 0.4 mm thick and 1 mm long on a 400 mm square plate: pass, no warning |
| A hole in the wrong place | pass | none | Diameters 3, 6, 10 mm: off by 0.1 mm less than the radius, all 3 pass; 0.1 mm more, all 3 fail |

- The overlapping parts that passed had triangle edges lying exactly along the line where the parts meet. Of 3,000 random pairs of boxes on one grid, 1,362 passed (all with the warning) and 1,638 failed. With `--parts 2`, all of those 1,362 fail.
- The reverse also happens: 20 finely meshed plates with a small stud cut into them all fail without `--parts`, but 14 of them pass with `--parts 2` (all with the warning `overlapping shells`).
- The 9 self-overlaps and folds that failed all had two identical faces lying exactly on each other. They fail as `duplicate faces` and the like, not as `shell cutting into itself`.
- Self-overlaps and folds are not checked above 200,000 faces, or when many long thin faces would make it too slow. The `shell cutting into itself` line then says `skipped`, and there is no warning. A tube of 200,064 faces and a plate of 47,996 faces that cut into themselves both passed.
- Zero-thickness faces and double inner walls fail as `duplicate faces` when the front and the back contain a triangle with the same three corners. When the front and the back are split along different diagonals, no triangle matches and the file can pass. Files that hold nothing but a zero-thickness sheet all failed (200 of 200).
- Giving the part count can also turn a fail into a pass. 100 zero-thickness sheets beside a box, 100 zero-thickness fins standing in the middle of a face, and 100 pairs of boxes of different sizes touching face to face all fail without `--parts`; with `--parts 2`, 50, 53 and 100 of them pass, with no warning.
- Flipped faces can pass too when they come together with a defect in this table. Of 100 pairs of boxes meeting face to face with one box turned inside out, 42 passed (all with the warning `branching edges`) and 58 failed.
- The real position of a hole is printed as `center` in its table line. Compare it with your drawing yourself.

A box with one triangle missing (output shortened):

```text
FAIL: 01_men_1mai_nuke.stl
  failed checks: watertight
  warnings: none
  [NG] watertight: open edges 3, hole outlines 1, hole outline positions [edges 3, length mm 120, center (13.3333333, 20, 0)]
```

- With a small table of dimensions, it also judges size, volume, area and hole diameter (not hole position) against your tolerances.
- In our tests, none of 258 files with a missing face, one face flipped, all faces flipped, a doubled face or an open outline passed. Overlaps and other defects were not in that set (see the table above).
- 351 files written by 19 programs and libraries (Blender, CadQuery, build123d, Gmsh and others) gave no false failure, with `--parts 2` given for the 35 that hold two separate parts; without it those fail. FreeCAD's own export has not been tried.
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

For your own file, copy it into this folder and change the name (keep the quotes):

```sh
.venv/bin/stl-kensa "my part.stl" --lang en
```

### Windows

1. Install "Python Install Manager" from the Microsoft Store (an older Python can stay).
2. Open the folder that contains `pyproject.toml`, type `cmd` in the address bar and press Enter.
3. Type these three lines one at a time (internet needed):

```bat
pymanager exec -V:3.12 -m venv .venv
.venv\Scripts\python -m pip install .
.venv\Scripts\python -m stl_kensa mihon\ng\01_men_1mai_nuke.stl --lang en
```

The sample has a hole, so `FAIL` is the right answer.

For your own file, copy it into the same folder and change the name (keep the quotes). Next time, do step 2 and then only this line:

```bat
.venv\Scripts\python -m stl_kensa "my part.stl" --lang en
```

Type `pymanager`, not `py`: an older Python may already own the `py` command. Options below, such as `--table`, go at the end of this line. Read `.venv/bin/` as `.venv\Scripts\`.

These four lines were checked on Windows 11. Installing from the Microsoft Store screen was not.

### Dimensions

For dimensions, add `--table table.yaml` (see `--help`):

```yaml
- size_x=40±0.2
- volume=24cm3±1%
- hole@Z(10,20)=6±0.1
```

`Z(10,20)` means the hole along Z that contains the point X=10, Y=20. Only its diameter is judged, not where its center is.

## Checked

Fail or unreadable (flipped faces and a wrong part count can still pass when they come together with a defect in the first table):

- Unreadable, not closed, faces turned over
- Two or more faces with the same three corners, one extra face on an edge (such as a single inner wall), a file that is only a zero-thickness sheet
- A number of separate parts other than `--parts N` (default 1)
- Clear overlaps between parts (not all; see the first table)
- Longest side under 0.1 mm or over 1 m
- Size, volume, area or hole diameter outside your table

Warnings only (still a pass):

- The overlaps, folds, edge contacts, zero-thickness faces, double inner walls and thin walls in the first table (some of them fail, and some give no warning)
- Zero-area faces that leave no hole, gaps up to 0.0001 mm (merged, count shown)
- Written normals that disagree with the faces, small format errors
- Longest side from 0.1 mm to under 3 mm (perhaps a unit mix-up)

## Not checked

- Size after printing, strength, supports
- Units: cm or inch files often pass (warning only under 3 mm). Check size
- Hole position
- Slanted holes

## Known limits

- Large shapes: beyond about 500 mm from the origin, STL number rounding can make a correct shape fail. This also happens to a small shape placed that far away.
- Cut-off ASCII files: a file cut exactly between two parts, or just before an inner cavity, can pass, sometimes without a warning. The part count (`--parts 2`) catches a missing part but not a missing cavity. For a cavity, put the volume in your table; a cavity smaller than the volume tolerance is still missed.
- Of 640 correct but unusually written files (with `--parts 2` for the 64 that hold two parts), 80 did not pass: decimal commas (20), UTF-16 (10), a face count one too high (10), Fortran `D` exponents (10), and sizes outside the unit rule, longest side under 0.1 mm or over 1 m (30).
- Files of about 100 MB took 14–36 seconds and up to 3 GB of memory on our machine.

## Output

Line 1: verdict. Line 3: warnings. Exit code 0 pass (even with warnings), 1 fail, 2 unreadable. `--out DIR`: JSON, report.

## Tests

```sh
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```

487 tests. On Windows 11, 483 pass, 2 are skipped (file names Windows does not allow) and 2 fail, because the test itself writes its sample tables with Windows line endings; the tool's answers are not affected. The counts of shapes were measured with 0.2.1, the 100 MB times with 0.2.0; 0.2.1 and 0.2.2 change only the version number and the documents.

MIT License. Dependencies: [THIRD_PARTY.md](THIRD_PARTY.md).
