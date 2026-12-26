"""Bonus 4: which conclusions survive when A, the weights, the price, the fees or the path change?"""
import numpy as np
from scipy.optimize import brentq

from .depeg import depeg
from .setup import CFG, DEPEG, FEE, LARGE, SMALL, TVL, make, save


def slip(pool, share):
    dx = share * TVL
    return 1 - pool.out(dx) / dx / pool.spot()


def case(label, price=DEPEG, A=None, weight=None, fees=None, steps=1):
    """One row: costs at the peg, LP results after the fall, and the three rankings."""
    fees = fees or {n: (FEE, 1.0) for n in ("v2", "curve", "bal80", "bal20")}
    kw = {"v2": {}, "curve": {"A": A}, "bal80": {"weight": weight},
          "bal20": {"weight": None if weight is None else 1 - weight}}
    small = {n: slip(make(n, **kw[n]), SMALL) for n in kw}
    large = {n: slip(make(n, **kw[n]), LARGE) for n in kw}
    lp = {n: depeg(n, price, *fees[n], steps=steps, **kw[n]) for n in kw}
    after = {}
    for n in kw:
        pool = make(n, **kw[n])
        pool.bal = pool.at_price(price)
        after[n] = slip(pool, LARGE)
    loss = {n: -r["vs_hold"] for n, r in lp.items()}
    return {"case": label, **{f"slip_{n}": v for n, v in large.items()}, **{f"loss_{n}": v for n, v in loss.items()},
            **{f"after_{n}": v for n, v in after.items()}, "arb_curve": lp["curve"]["profit"] / TVL,
            "traders": all(bool(s["curve"] < s["v2"] < min(s["bal80"], s["bal20"])) for s in (small, large)),
            "lps": bool(loss["curve"] > loss["v2"] > max(loss["bal80"], loss["bal20"])),
            "stress": bool(after["curve"] > after["v2"])}


def scan():
    """Dense search for the region where each ranking fails."""
    prices, weights = np.linspace(0.50, 0.99, 50), np.linspace(0.51, 0.99, 49)
    loss = lambda n, p, **kw: 1 - make(n, **kw).at_price(p) @ [p, 1] / (make(n, **kw).bal @ [p, 1])
    v2 = np.array([loss("v2", p) for p in prices])
    curve_ok = all((np.array([loss("curve", p, A=A) for p in prices]) > v2).all() for A in np.geomspace(10, 10_000, 31))
    flips = [(w, p) for w in weights for k, p in enumerate(prices)
             if max(loss("bal80", p, weight=w), loss("bal80", p, weight=1 - w)) >= v2[k]]
    curve_cheap = all(slip(make("curve", A=A), s) < slip(make("v2"), s) for A in np.geomspace(10, 10_000, 31)
                      for s in np.geomspace(1e-4, 0.3, 31))
    cheaper = [(x, slip(make("v2"), s) - slip(make("bal80", weight=x), s)) for w in weights for x in (w, 1 - w)
               for s in (SMALL, LARGE) if slip(make("bal80", weight=x), s) <= slip(make("v2"), s)]
    widest = max(w for w, _ in flips)
    below = lambda w: brentq(lambda p: loss("bal80", p, weight=w) - loss("v2", p), 0.40, 0.999)
    assert all(loss("bal80", p, weight=1 - w) < loss("v2", p) for w in weights for p in prices)  # USDT-heavy never flips
    return {"curve_worst_for_lps": bool(curve_ok), "curve_cheapest_for_traders": bool(curve_cheap),
            "balancer_cheaper_than_v2": cheaper,  # (weight, saving) where Balancer is not the dearest
            # Pools with slightly more USDC than USDT can lose more than Uniswap v2, in percent
            "flip_max_weight": widest, "flip_price_51": below(0.51), "flip_price_widest": below(widest)}


def run():
    s = CFG["sensitivity"]
    pct = lambda w: f"{100 * w:.0f}/{100 - 100 * w:.0f}"
    rows = [case("Base case")]
    rows += [case(f"A = {A:,}", A=A) for A in s["A"] if A != CFG["pools"]["curve"]["A"]]
    rows += [case(f"Weights {pct(w)}", weight=w) for w in s["weight"] if w != CFG["pools"]["bal80"]["weight"]]
    rows += [case(f"USDC at {p:.2f}", price=p) for p in s["price"] if p != DEPEG]
    rows += [case("No fees", fees={n: (0.0, 1.0) for n in CFG["pools"]}),
             case("Typical fees", fees=CFG["fee"]["typical"])]
    rows += [case(f"Fall in {k} steps", steps=k) for k in s["steps"] if k > 1]
    save("sensitivity", rows)
    return {"cases": {r["case"]: r for r in rows}, "scan": scan()}
