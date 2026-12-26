"""Requirement 3: USDC falls outside, arbitrage follows, and the LPs are left with the result."""
import numpy as np

from .arbitrage import arbitrage, lp_result
from .setup import CFG, DEPEG, FEE, NAMES, TVL, make, save


def depeg(name, price=DEPEG, fee=FEE, lp_share=1.0, steps=1, **kw):
    """Move the outside price from 1 to `price` in equal steps, arbitraging after each one."""
    pool = make(name, fee, lp_share, **kw)
    start = pool.bal.copy()
    flow = {"net_sold": 0.0, "turnover": 0.0, "profit": 0.0, "fees": 0.0}
    for p in np.linspace(1, price, steps + 1)[1:]:
        for k, v in arbitrage(pool, p).items():
            flow[k] += v
    x, y = pool.bal
    return {"pool": name, "price": price, "fee": fee, "x0": start[0], "y0": start[1], "x1": x, "y1": y,
            "units0": start[0] / start.sum(), "units1": x / (x + y),
            "worth0": start[0] / (start[0] + start[1]), "worth1": x * price / pool.value(price),
            "pool_price": pool.spot(), **flow, **lp_result(pool, start, price)}


def run():
    table = [depeg(n, fee=f) for f in (FEE, 0.0) for n in NAMES]
    save("depeg", table)
    grid = np.round(np.linspace(1.0, CFG["depeg"]["lowest"], 101), 4)
    save("depeg_sweep", [{k: r[k] for k in ("pool", "price", "fee", "units1", "vs_hold", "total")}
                         for f in (FEE, 0.0) for n in NAMES for r in (depeg(n, p, f) for p in grid)])
    fee, free = ({r["pool"]: r for r in table if r["fee"] == f} for f in (FEE, 0.0))
    return {"fee": fee, "free": free, "tvl": TVL,
            "cap": (1 - DEPEG) / (1 + DEPEG)}  # Curve's loss against holding as A grows without limit
