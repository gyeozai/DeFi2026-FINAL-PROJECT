"""Run every experiment, then write the figures, the LaTeX values and overleaf.zip: python -m amm"""
import zipfile
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

from .setup import OVERLEAF, ROOT, run_module, save_summary

EXPERIMENTS = ["validation", "trading", "depeg", "sensitivity", "tradeoff", "aftermath", "march2023"]
OUTPUTS = ["figures", "tex"]


def pack():
    """Overleaf's Upload Project takes a zip. Fixed dates make the archive reproducible."""
    with zipfile.ZipFile(ROOT / "overleaf.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(p for p in OVERLEAF.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(path.relative_to(OVERLEAF).as_posix(), (2026, 12, 23, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes())


if __name__ == "__main__":
    # Linux would start the workers differently from macOS; "spawn" is the same on both
    with ProcessPoolExecutor(len(EXPERIMENTS), mp_context=get_context("spawn")) as pool:
        save_summary("summary", dict(zip(EXPERIMENTS, pool.map(run_module, EXPERIMENTS))))
        print("results/   ", ", ".join(EXPERIMENTS))
        list(pool.map(run_module, OUTPUTS))
    pack()
    print("overleaf/   figures, generated values and tables; packed as overleaf.zip")
