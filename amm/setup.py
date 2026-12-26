"""Configuration, the four pools of the study, and small helpers shared by the experiments."""
import csv
import importlib
import json
import pathlib

import yaml

from .pools import StableSwap, UniswapV2, Weighted

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA, RESULTS, OVERLEAF = ROOT / "data", ROOT / "results", ROOT / "overleaf"
CFG = yaml.safe_load((ROOT / "config.yaml").read_text())

P0, TVL = CFG["price_0"], CFG["tvl"]
NAMES = list(CFG["pools"])
FEE, DEPEG = CFG["fee"]["common"], CFG["depeg"]["price"]
SMALL, LARGE = CFG["trades"]["small"], CFG["trades"]["large"]


def make(name, fee=0.0, lp_share=1.0, A=None, weight=None):
    """A fresh pool worth TVL whose own spot-price rule gives P0 at the start."""
    if name == "v2":
        return UniswapV2([TVL / 2 / P0, TVL / 2], fee, lp_share)
    if name == "curve":
        return StableSwap([TVL / 2 / P0, TVL / 2], CFG["pools"]["curve"]["A"] if A is None else A, fee, lp_share)
    w = CFG["pools"][name]["weight"] if weight is None else weight
    return Weighted([w * TVL / P0, (1 - w) * TVL], w, fee, lp_share)


def run_module(name):
    """Run amm/<name>.py. Worker processes can import this from here, but not from __main__."""
    return importlib.import_module(f"amm.{name}").run()


def save(name, rows):
    """Write a list of dicts to results/<name>.csv."""
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / f"{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def save_summary(name, summary):
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(summary, indent=1, default=float) + "\n")


def load_csv(path):
    with open(path) as f:
        return list(csv.DictReader(f))
