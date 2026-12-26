"""Requirement 2: sell USDC into each pool, from tiny to very large."""
import numpy as np

from .setup import CFG, FEE, LARGE, NAMES, P0, SMALL, TVL, make, save


def trade(name, share, fee=FEE):
    """One sale worth `share` of TVL. Slippage is the curve's part of the cost, so it excludes the fee."""
    dx = share * TVL / P0
    pool = make(name, fee)
    limit = CFG["balancer_max_in"] * pool.bal[0] if name.startswith("bal") else np.inf
    allowed = dx * (1 - fee) <= limit
    slippage = 1 - pool.out(dx) / dx / P0
    got = pool.swap(dx)
    cost = 1 - got / dx / P0
    return {"pool": name, "share": share, "usdc_in": dx, "usdt_out": got, "avg_price": got / dx,
            "slippage": slippage, "fee_part": cost - slippage, "cost": cost, "one_swap": bool(allowed)}


def run():
    table = [trade(n, s) for s in (SMALL, LARGE) for n in NAMES]
    save("trading", table)
    save("trading_sweep", [trade(n, s) for n in NAMES for s in np.geomspace(*CFG["trades"]["sweep"], 141)])
    out = {size: {r["pool"]: r for r in table if r["share"] == s} for size, s in (("small", SMALL), ("large", LARGE))}
    # exact input that reaches Balancer's cap, as a share of TVL
    out["cap"] = {n: CFG["balancer_max_in"] * make(n).bal[0] / (1 - FEE) / TVL for n in ("bal80", "bal20")}
    return out
