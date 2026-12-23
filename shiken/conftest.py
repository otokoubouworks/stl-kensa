"""見本51個は、試験のたびに一時の場所へ作り直す（包みの mihon/ には、そのうち8個だけ入っている）。"""
import atexit, json, shutil, sys, tempfile
from pathlib import Path
KO = Path(__file__).resolve().parent
sys.path.insert(0, str(KO))
try:
    import stl_kensa  # noqa: F401  入れた物が有ればそれを試す
except ModuleNotFoundError:
    sys.path.insert(0, str(KO.parent / "src"))
import mihon_tsukuru
HAKO = KO.parent                    # 包みを解いたフォルダー
MIHON = Path(tempfile.mkdtemp(prefix="stl-kensa-"))
atexit.register(shutil.rmtree, MIHON, ignore_errors=True)
mihon_tsukuru.main(MIHON)
SEIKAI = json.loads((MIHON / "seikai.json").read_text(encoding="utf-8"))
