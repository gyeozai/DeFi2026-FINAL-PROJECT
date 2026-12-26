"""Arbitrage against an outside market, and what it leaves the liquidity providers."""


def arbitrage(pool, price, tol=1e-12):
    """Trade with a two-coin pool until no trade is profitable at the outside `price`.

    Arbitrageurs compete, so they sell USDC to the pool while spot x (1 - fee) > price and
    buy it while spot < price x (1 - fee). Fees that stay in the pool move its price again,
    hence the loop. Returns USDC sold to the pool (net), profit and fees, in USDT at `price`.
    """
    keep, net_sold, turnover, profit, fees = 1 - pool.fee, 0.0, 0.0, 0.0, 0.0
    for _ in range(10_000):
        q = pool.spot()
        if q * keep > price * (1 + tol):
            i, target, worth_in, worth_out = 0, price / keep, price, 1.0
        elif q < price * keep * (1 - tol):
            i, target, worth_in, worth_out = 1, price * keep, 1.0, price
        else:
            return {"net_sold": net_sold, "turnover": turnover, "profit": profit, "fees": fees}
        dx = pool.at_price(target)[i] - pool.bal[i]
        if pool.fee_on == "input":
            dx /= keep
            fees += dx * pool.fee * worth_in
        got = pool.swap(dx, i, 1 - i)
        if pool.fee_on == "output":
            fees += got * pool.fee / keep * worth_out
        net_sold += dx if i == 0 else -got
        turnover += dx * worth_in
        profit += got * worth_out - dx * worth_in
    raise RuntimeError("arbitrage did not converge")


def lp_result(pool, start, price, price_0=1.0):
    """LP position against holding the same `start` balances, both valued at the outside price."""
    before = start[0] * price_0 + start[1]
    hold = start[0] * price + start[1]
    value = pool.value(price)
    return {"before": before, "hold": hold, "value": value, "vs_hold": value / hold - 1,
            "loss": hold - value, "total": value / before - 1, "market": hold / before - 1}
