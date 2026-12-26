"""Bonus 2: trading after the depeg, and what fees would have to repay."""
import json

from scipy.optimize import brentq

from .depeg import depeg
from .setup import CFG, DATA, DEPEG, LARGE, NAMES, SMALL, TVL, make
from .sensitivity import slip


def fallen(name, price=DEPEG):
    pool = make(name)
    pool.bal = pool.at_price(price)
    return pool


def run():
    worse = lambda s: slip(fallen("curve"), s) - slip(fallen("v2"), s)
    out = {"after": {n: {"small": slip(fallen(n), SMALL), "large": slip(fallen(n), LARGE)} for n in NAMES},
           "size_cross": brentq(worse, 1e-3, 0.2),
           "price_large": brentq(lambda p: slip(fallen("curve", p), LARGE) - slip(fallen("v2", p), LARGE), 0.86, 0.97)}

    # Volume that would refill the LPs' loss, as a multiple of pool value, at each protocol's usual fee
    turnover = {}
    for n in NAMES:
        fee, share = CFG["fee"]["typical"][n]
        r = depeg(n, fee=fee, lp_share=share)
        turnover[n] = {"loss": -r["vs_hold"], "loss_usd": r["loss"], "lp_fee": fee * share,
                       "turnover": r["loss"] / (fee * share) / TVL}
    out["break_even"] = turnover
    real = next(f for f in json.loads((DATA / "chain_facts.json").read_text()) if f["time_utc"].startswith("2023-03-09"))
    fee, share = real["threepool_fee"], 1 - real["threepool_admin_share"]
    out["break_even_3pool"] = depeg("curve", fee=fee, lp_share=share)["loss"] / (fee * share) / TVL

    # A crisis fee: how high must it be to protect the LPs during the fall itself?
    full = -depeg("curve", fee=0.0)["vs_hold"]
    out["half_loss_fee"] = brentq(lambda f: -depeg("curve", fee=f)["vs_hold"] - full / 2, 0.001, 0.11)

    # What fees really paid, from the growth of an LP token's claim on chain
    facts = {f["time_utc"][:7] + ("-15" if f["block"] == 16_829_609 else ""): f
             for f in json.loads((DATA / "chain_facts.json").read_text())}
    before, start, end = facts["2022-03"], facts["2023-03"], facts["2023-03-15"]
    out["lp_growth"] = {k: {"year": start[c] / before[c] - 1, "five_days": end[c] / start[c] - 1}
                        for k, c in (("3pool", "threepool_virtual_price"), ("v2", "v2_sqrt_k_per_lp"))}
    return out
