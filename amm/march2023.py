"""Bonus 3: the model against what Kraken and Ethereum recorded during the USDC depeg of March 2023."""
import datetime as dt

import numpy as np

from .pools import StableSwap, UniswapV2
from .setup import DATA, load_csv, save

START = "2023-03-10T00:00:00Z"
COINS = ("dai", "usdc", "usdt")
STRESS = 0.99  # "during the depeg" means USDC below this on Kraken


def seconds(stamp):
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def kraken(pair):
    """Volume-weighted price in each 5-minute bar, placed at the middle of the bar."""
    bars = load_csv(DATA / f"kraken_{pair}_5min.csv")
    return np.array([seconds(b["time_utc"]) + 150 for b in bars]), np.array([float(b["vwap"]) for b in bars])


def against_holding(held, start, prices):
    """Value of the holdings over time, relative to keeping the `start` holdings."""
    return (held * prices).sum(1) / (prices @ start) - 1


def run():
    rows = [r for r in load_csv(DATA / "chain_march2023.csv") if r["time_utc"] >= START]
    col = lambda *names: np.array([[float(r[n]) for n in names] for r in rows]).squeeze()
    t = np.array([seconds(r["time_utc"]) for r in rows])
    usdc, dai = np.interp(t, *kraken("usdcusdt")), np.interp(t, *kraken("daiusdt"))
    one = np.ones(len(t))

    # Holdings per LP token, so that deposits and withdrawals by others drop out
    three = col(*[f"threepool_{c}" for c in COINS])
    held3 = three / col("threepool_lp_supply")[:, None]
    held2 = col("v2_usdc", "v2_usdt") / col("v2_lp_supply")[:, None]
    price3, price2 = np.c_[dai, usdc, one], np.c_[usdc, one]
    A, fee = col("threepool_A")[0], col("threepool_fee")[0]

    # Model: the same starting holdings, moved along a fee-free curve to Kraken's prices
    curve3, curve2 = StableSwap(held3[0], A / 9), UniswapV2(held2[0])
    model3 = np.array([curve3.at_prices(p) for p in price3])
    model2 = np.array([curve2.at_price(p) for p in usdc])
    usdt = lambda held: held[:, -1] / held.sum(1)

    # The same model with the fee income that the chain recorded: growth of the invariant per LP token
    size3 = np.array([StableSwap(h, A / 9).D() for h in held3])
    size2 = np.sqrt(held2.prod(1))
    paid3, paid2 = model3 * (size3 / size3[0])[:, None], model2 * (size2 / size2[0])[:, None]

    s = {"time_utc": [r["time_utc"] for r in rows], "kraken": usdc, "kraken_dai": dai,
         "pool3": col("threepool_price_1k") / (1 - fee), "pool2": held2[:, 1] / held2[:, 0],
         "sale_20m": col("threepool_price_20m"),
         "usdt3": usdt(held3), "usdt3_model": usdt(model3), "usdt2": usdt(held2), "usdt2_model": usdt(model2),
         "lp3": against_holding(held3, held3[0], price3), "lp3_model": against_holding(model3, held3[0], price3),
         "lp2": against_holding(held2, held2[0], price2), "lp2_model": against_holding(model2, held2[0], price2),
         "lp3_with_fees": against_holding(paid3, held3[0], price3), "lp2_with_fees": against_holding(paid2, held2[0], price2)}
    save("march2023", [dict(zip(s, v)) for v in zip(*s.values())])

    at = lambda k: {n: (v[k] if isinstance(v[k], str) else float(v[k])) for n, v in s.items()}
    low, thin, stress = int(np.argmin(s["lp3"])), int(np.argmin(s["usdt3"])), usdc < STRESS
    gap = lambda k: {q: float(np.quantile(np.abs(s[k] / usdc - 1)[stress], x)) for q, x in (("median", 0.5), ("p95", 0.95))}
    miss = lambda k, model: np.abs(s[k] - s[model])
    bars = load_csv(DATA / "kraken_usdcusdt_5min.csv")
    par, off = (usdt(curve3.at_prices([p, p, 1.0])[None])[0] for p in (1.0, 0.9999))
    return {"n": len(rows), "n_stress": int(stress.sum()), "A": A, "fee": fee,
            "first": at(0), "trough": at(low), "thinnest": at(thin), "last": at(-1),
            "tvl3_first": three[0].sum(), "tvl3_thinnest": three[thin].sum(), "usdt3_left": three[thin, 2],
            "gap3": gap("pool3"), "gap2": gap("pool2"),
            "share_per_bp": par - off,  # how far 3pool's USDT share moves when DAI and USDC slip by 1 bp
            "stress_error": {k: float(miss(k, f"{k}_model")[stress].mean()) for k in ("usdt3", "usdt2", "lp3", "lp2")},
            "worst_error": {k: float(miss(k, f"{k}_model").max()) for k in ("lp3", "lp2")},
            "error_with_fees": {k: float(miss(k, f"{k}_with_fees")[stress].mean()) for k in ("lp3", "lp2")},
            "worst_with_fees": {k: float(miss(k, f"{k}_with_fees").max()) for k in ("lp3", "lp2")},
            "lp2_low": float(s["lp2"].min()), "lp2_model_low": float(s["lp2_model"].min()),
            "kraken_low": min(float(b["low"]) for b in bars), "kraken_low_vwap": min(float(b["vwap"]) for b in bars),
            "kraken_trades": sum(int(b["trades"]) for b in bars)}
