"""Bonus 1: one price line sets both the sellers' bill and the LPs' bill."""
import numpy as np
from scipy.optimize import brentq

from .setup import DEPEG, NAMES, TVL, make, save

PROBE = 0.01  # sale used on the trade-off map, share of TVL


def bills(name, price=DEPEG):
    """Split the fall in value of the USDC that the pool buys on the way from 1 to `price`."""
    pool = make(name)
    x, y = pool.bal
    x1, y1 = pool.at_price(price)
    sold, avg = x1 - x, (y - y1) / (x1 - x)
    return {"pool": name, "sold": sold, "avg_price": avg, "seller": sold * (1 - avg), "lp": sold * (avg - price),
            "total": sold * (1 - price), "lp_part": (avg - price) / (1 - price)}


def bid_curve(name, lowest=DEPEG, points=241):
    """USDC the pool has bought by the time its marginal price is q."""
    pool = make(name)
    return [{"pool": name, "price": q, "sold": pool.at_price(q)[0] - pool.bal[0]} for q in np.linspace(1, lowest, points)]


def on_map(pool, price=DEPEG, size=PROBE):
    """(slippage of the probe sale at the peg, LP loss against holding at `price`)."""
    dx = size * TVL
    return 1 - pool.out(dx) / dx, 1 - pool.at_price(price) @ [price, 1] / (pool.bal @ [price, 1])


def run():
    split = [bills(n) for n in NAMES]
    save("tradeoff_bills", split)
    save("tradeoff_bid_curves", [r for n in NAMES for r in bid_curve(n)])
    families = [("curve", f"{A:g}", make("curve", A=A)) for A in np.geomspace(0.05, 10_000, 107)]
    families += [("weighted", f"{w:.3f}", make("bal80", weight=w)) for w in np.linspace(0.05, 0.95, 91)]
    rows = [dict(zip(("family", "parameter", "slippage", "loss"), (f, k, *on_map(p)))) for f, k, p in families]
    save("tradeoff_map", rows)
    def after_sale(n, sold):
        pool = make(n)
        pool.swap(sold)
        return pool.spot()

    # Price down to which Curve's line stays above v2's, and v2's above both Balancer lines
    crossing = after_sale("v2", brentq(lambda s: after_sale("curve", s) - after_sale("v2", s), 0.45 * TVL, 0.58 * TVL))
    sales = np.geomspace(1e-4, 0.9, 400) * TVL
    ordered = [s for s in sales if after_sale("v2", s) > crossing]
    assert all(after_sale("curve", s) > after_sale("v2", s) > max(after_sale("bal80", s), after_sale("bal20", s)) for s in ordered)

    marks = {f"curve_{A}": on_map(make("curve", A=A)) for A in (10, 100, 1000, 10000)}
    marks |= {n: on_map(make(n)) for n in NAMES}
    return {"bills": {r["pool"]: r for r in split}, "marks": marks, "probe": PROBE, "line_cross": crossing}
