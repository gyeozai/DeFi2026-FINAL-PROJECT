"""Run every experiment, then draw the figures and write the tables of the report: python -m amm"""
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

from .setup import run_module, save_summary

EXPERIMENTS = ["validation", "trading", "depeg", "sensitivity", "tradeoff", "aftermath", "march2023"]
OUTPUTS = ["figures", "tex"]


if __name__ == "__main__":
    # Linux would start the workers differently from macOS; "spawn" is the same on both
    with ProcessPoolExecutor(len(EXPERIMENTS), mp_context=get_context("spawn")) as pool:
        save_summary("summary", dict(zip(EXPERIMENTS, pool.map(run_module, EXPERIMENTS))))
        print("experiments done:", ", ".join(EXPERIMENTS))
        list(pool.map(run_module, OUTPUTS))
    print("written: results/, results/figures/ and results/tables/")
