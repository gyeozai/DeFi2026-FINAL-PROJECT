"""Bonus 4: check the models against deployed contracts, published examples and accounting identities."""
import json

import numpy as np

from .arbitrage import arbitrage, lp_result
from .pools import StableSwap, UniswapV2, Weighted
from .setup import CFG, DATA, DEPEG, FEE, LARGE, NAMES, TVL, load_csv, make, save

QUOTES = json.loads((DATA / "contract_quotes.json").read_text())
TINY_A = 1e-9


# --- Curve's own integer algorithm, ported from StableSwap3Pool.vy -------------------------------

def integer_get_dy(balances, rates, amp, fee, i, j, dx):
    """get_D, get_y and get_dy with the contract's integer divisions; amounts in token units."""
    n, unit = len(balances), 10**18
    xp = [b * r // unit for b, r in zip(balances, rates)]
    ann, D = amp * n, sum(xp)
    for _ in range(255):
        P = D
        for x in xp:
            P = P * D // (x * n)
        last, D = D, (ann * sum(xp) + P * n) * D // ((ann - 1) * D + (n + 1) * P)
        if abs(D - last) <= 1:
            break
    c, total = D, 0
    for k in range(n):
        if k != j:
            x = xp[k] + (dx * rates[i] // unit if k == i else 0)
            total += x
            c = c * D // (x * n)
    c, b, y = c * D // (ann * n), total + D // ann, D
    for _ in range(255):
        last, y = y, (y * y + c) // (2 * y + b - D)
        if abs(y - last) <= 1:
            break
    dy = (xp[j] - y - 1) * unit // rates[j]
    return dy - fee * dy // 10**10


def threepool_quotes():
    """Yield (pool in coins, i, j, dx, contract answer, integer port answer, units) for 3pool."""
    rates, units = [10**18, 10**30, 10**30], np.array([1e18, 1e6, 1e6])
    for block in QUOTES["march_2023"]:
        t = block["threepool"]
        pool = StableSwap(np.array(t["balances"]) / units, t["A"] / 9, t["fee_1e10"] / 1e10)
        for i, j, dx, answer in t["quotes"]:
            port = integer_get_dy(t["balances"], rates, t["A"], t["fee_1e10"], i, j, dx)
            yield pool, i, j, dx, answer, port, units


def contract_gaps():
    """Largest relative gap between our quotes and the deployed contracts, by contract."""
    gaps = {"3pool": [], "v2": [], "balancer": [], "usdc_usdt": []}
    ported = 0
    for pool, i, j, dx, answer, port, units in threepool_quotes():
        gaps["3pool"].append(pool.quote(dx / units[i], i, j) * units[j] / answer - 1)
        ported += port == answer
    for block in QUOTES["march_2023"]:
        v2, bal = block["uniswap_v2"], block["balancer_80_20"]
        for i, j, dx, answer in v2["quotes"]:
            gaps["v2"].append(UniswapV2(v2["reserves"], 0.003).quote(dx, i, j) / answer - 1)
        pool = Weighted(bal["balances"], bal["weights_1e18"][0] / 1e18, bal["fee_1e18"] / 1e18)
        for i, j, dx, answer in bal["quotes"]:
            gaps["balancer"].append(pool.quote(dx, i, j) / answer - 1)
    live = QUOTES["usdc_usdt_pool"]
    pool = StableSwap(live["balances"], live["A"] / 2)
    base, off_peg = live["fee_1e10"] / 1e10, live["off_peg_1e10"] / 1e10
    for i, j, dx, answer in live["quotes"]:
        gross = pool.out(dx, i, j)
        a, b = pool.bal[i] + dx / 2, pool.bal[j] - gross / 2  # the contract averages before and after
        fee = off_peg * base / ((off_peg - 1) * 4 * a * b / (a + b) ** 2 + 1)
        gaps["usdc_usdt"].append(gross * (1 - fee) / answer - 1)
    return {k: (len(v), float(np.max(np.abs(v)))) for k, v in gaps.items()}, ported


# --- Checks ---------------------------------------------------------------------------------------

def check(group, name, expected, got, tol, unit="", source=""):
    return {"group": group, "check": name, "expected": expected, "got": float(got), "tolerance": tol,
            "unit": unit, "source": source, "ok": bool(abs(got - expected) <= tol)}


def limits():
    """A -> 0 and w = 1/2 must both be Uniswap v2."""
    base = make("v2")
    twins = [make("curve", A=TINY_A), make("bal80", weight=0.5)]
    gap = 0.0
    for twin in twins:
        for size in np.geomspace(1e-5, 1, 40) * TVL:
            gap = max(gap, abs(twin.out(size) / base.out(size) - 1))
        for price in np.linspace(0.3, 1.8, 40):
            gap = max(gap, np.abs(twin.at_price(price) / base.at_price(price) - 1).max())
    return [check("Limits", "A = 0 and w = 1/2 reproduce Uniswap v2", 0, gap, 1e-7, source="identity")]


def published():
    il = lambda pool, start, price: pool.at_price(price) @ [price, 1] / (start @ np.array([price, 1])) - 1
    rows = []
    v2 = UniswapV2([1.0, 1.0])
    rows.append(check("Published", "v2, 5x price move: loss against holding", -25.5,
                      100 * il(v2, v2.bal, 5.0), 0.05, "%", "uniswapdocs"))
    comp = Weighted([32 * 250.0, 2000.0], 0.8)  # COMP doubles, WETH +15%: only the ratio matters
    ratio = 2 / 1.15
    rows.append(check("Published", "Balancer 80/20 example: loss against holding", -2.160894,
                      100 * il(comp, comp.bal, ratio), 1e-6, "%", "balancerdocs"))
    eth = UniswapV2([10.0, 20_000.0], 0.003)
    rows.append(check("Published", "Slides W11-1 p.282: USDC for 1 ETH", 1813.22, eth.swap(1.0), 0.005, "USDC", "W11-1"))
    rows.append(check("Published", "Slides W11-1 p.282: k after the swap", 200_054.56, eth.bal.prod(), 0.005, "", "W11-1"))
    # The slide's $23.41 loss comes from rounding 19.0693 ETH to 19.07; unrounded it is $23.82
    eth = UniswapV2([20.0, 10_000.0]).at_price(550.0)
    rows.append(check("Published", "Slides W11-1 p.292: ETH after arbitrage", 19.07, eth[0], 0.005, "ETH", "W11-1"))
    rows.append(check("Published", "Slides W11-1 p.292: DAI after arbitrage", 10_488.09, eth[1], 0.005, "DAI", "W11-1"))
    ust = UniswapV2([300.0, 300.0])
    rows.append(check("Published", "Slides W13 p.60: received for 100M UST", 75, ust.swap(100.0), 1e-9, "M", "W13"))
    rows.append(check("Published", "Slides W13 p.60: price move", -43.75, 100 * (ust.spot() - 1), 1e-9, "%", "W13"))
    sushi = UniswapV2([17.65, 37.0], 0.003)  # $74K pool, so $37K of AAVE
    rows.append(check("Published", "Slides W8-3 p.170: out for 18,000 WETH", 36.0, sushi.swap(18_000.0), 1.0, "K USD", "W8-3"))
    return rows


def bounds():
    """A balanced pool's total loss lies between 1 - sqrt(p) and 1 - p."""
    worst, widest = 0.0, 0.0
    for price in np.linspace(0.30, 0.99, 70):
        for A in (TINY_A, 1, 10, 100, 1000, 10000):
            loss = 1 - make("curve", A=A).at_price(price) @ [price, 1] / TVL
            worst = max(worst, 1 - np.sqrt(price) - loss, loss - (1 - price))
            if A == 100 and price < 0.9:
                widest = max(widest, 1 - price - loss)
    return [check("Bounds", "v2 and Curve losses inside [1 - sqrt(p), 1 - p]", 0, max(worst, 0), 1e-9, "", "lixu"),
            check("Bounds", "Gap to 1 - p at A = 100 (paper says under $0.02)", 0.024, widest, 0.0005, "USD", "lixu")]


def accounting():
    drift, books, bills = 0.0, 0.0, 0.0
    for name in NAMES:
        pool = make(name)
        for size in (0.001, 0.05, 0.3):
            after = make(name)
            after.swap(size * TVL)
            back = after.at_price(pool.spot())  # same curve, so moving back must return the start
            drift = max(drift, np.abs(back / pool.bal - 1).max())
        for fee in (0.0, 0.0004, 0.003, 0.01):
            pool = make(name, fee)
            start = pool.bal.copy()
            profit = arbitrage(pool, DEPEG)["profit"]
            books = max(books, abs(profit - lp_result(pool, start, DEPEG)["loss"]) / TVL)
        x, y = make(name).bal
        x1, y1 = make(name).at_price(DEPEG)
        sold, paid = x1 - x, y - y1
        bills = max(bills, abs((sold - paid) + (paid - sold * DEPEG) - sold * (1 - DEPEG)) / TVL)
    return [check("Accounting", "Zero-fee swaps stay on the curve", 0, drift, 1e-9),
            check("Accounting", "Arbitrage profit = LP loss against holding, any fee", 0, books, 1e-12),
            check("Accounting", "Seller's bill + LP's bill = sold x (1 - p)", 0, bills, 1e-12)]


def contracts():
    gaps, ported = contract_gaps()
    label = {"3pool": "Curve 3pool, closed form", "v2": "Uniswap v2 router", "balancer": "Balancer 80/20",
             "usdc_usdt": "Curve USDC/USDT pool, closed form"}
    rows = [check("Contracts", "Curve 3pool, integer port: exact matches", gaps["3pool"][0], ported, 0, "quotes")]
    rows += [check("Contracts", f"{label[k]}: largest gap over {n} quotes", 0, g, 1e-6) for k, (n, g) in gaps.items()]
    unit = 10**6
    out = integer_get_dy([5 * 10**6 * unit] * 2, [10**30] * 2, 200, 0, 0, 1, 500_000 * unit)
    ours = make("curve")
    rows.append(check("Contracts", "Integer port, A() = 200: slippage of the 5% sale", 1e4 * (1 - ours.out(LARGE * TVL) / (LARGE * TVL)),
                      1e4 * (1 - out / (500_000 * unit)), 1e-6, "bps"))
    low = min(load_csv(DATA / "chain_march2023.csv"), key=lambda r: float(r["threepool_usdt"]) /
              sum(float(r[f"threepool_{c}"]) for c in ("dai", "usdc", "usdt")))
    coins = [float(low[f"threepool_{c}"]) for c in ("dai", "usdc", "usdt")]
    rows.append(check("Contracts", "3pool's lowest USDT share (Galaxy: 1.39%)", 1.39, 100 * coins[2] / sum(coins), 0.01, "%", "galaxy"))
    return rows


def run():
    rows = contracts() + limits() + published() + bounds() + accounting()
    save("validation", rows)
    failed = [r["check"] for r in rows if not r["ok"]]
    if failed:
        raise SystemExit("validation failed: " + "; ".join(failed))
    gaps, ported = contract_gaps()
    return {"checks": len(rows), "quotes": sum(n for n, _ in gaps.values()), "ported": ported,
            "gap": {k: g for k, (_, g) in gaps.items()}, "rows": {r["check"]: r["got"] for r in rows}}
