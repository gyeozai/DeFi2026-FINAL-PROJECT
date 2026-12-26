"""Property tests on random pools, plus the checks in amm/validation.py that the report quotes."""
import numpy as np
import pytest

from amm import validation
from amm.arbitrage import arbitrage
from amm.pools import StableSwap, UniswapV2, Weighted

RNG = np.random.default_rng(2023)


def random_pool(kind, fee=0.0, lp_share=1.0):
    x, y = RNG.uniform(1, 20, 2) * 1e6
    if kind == "v2":
        return UniswapV2([x, y], fee, lp_share)
    if kind == "curve":
        return StableSwap([x, y], 10 ** RNG.uniform(0, 4), fee, lp_share)
    return Weighted([x, y], RNG.uniform(0.05, 0.95), fee, lp_share)


KINDS = pytest.mark.parametrize("kind", ["v2", "curve", "weighted"])


@pytest.mark.parametrize("row", validation.contracts() + validation.limits() + validation.published()
                         + validation.bounds() + validation.accounting(), ids=lambda r: r["check"])
def test_validation(row):
    assert row["ok"], row


@KINDS
def test_at_price_hits_the_price_on_the_same_curve(kind):
    for _ in range(40):
        pool = random_pool(kind)
        price = RNG.uniform(0.4, 1.6)
        target = pool.at_price(price)
        moved = type(pool).__new__(type(pool))
        moved.__dict__.update(pool.__dict__, bal=target)
        assert moved.spot() == pytest.approx(price, rel=1e-8)
        assert moved.at_price(pool.spot()) == pytest.approx(pool.bal, rel=1e-6)


@KINDS
def test_zero_fee_swaps_are_path_independent_and_reversible(kind):
    for _ in range(40):
        pool = random_pool(kind)
        start, size = pool.bal.copy(), RNG.uniform(0.01, 1.5) * pool.bal[0]
        once = pool.out(size)
        split = pool.swap(0.3 * size) + pool.swap(0.7 * size)
        assert split == pytest.approx(once, rel=1e-9)
        pool.swap(split, 1, 0)
        assert pool.bal == pytest.approx(start, rel=1e-8)


@KINDS
def test_marginal_price_is_the_spot_price(kind):
    for _ in range(40):
        pool = random_pool(kind)
        dx = 1e-6 * pool.bal[0]
        assert pool.out(dx) / dx == pytest.approx(pool.spot(), rel=1e-3)
        assert pool.spot(0, 1) * pool.spot(1, 0) == pytest.approx(1, rel=1e-12)


@KINDS
@pytest.mark.parametrize("fee, lp_share", [(0.0, 1.0), (0.0004, 0.5), (0.003, 1.0), (0.05, 1.0)])
def test_no_profitable_trade_survives_arbitrage(kind, fee, lp_share):
    """Brute force: after arbitrage, no sale or purchase of any size makes money."""
    for _ in range(12):
        pool, price = random_pool(kind, fee, lp_share), RNG.uniform(0.5, 1.5)
        before = pool.value(price)
        result = arbitrage(pool, price)
        assert result["profit"] >= 0
        lost = before - pool.value(price)  # LPs lose the profit plus any protocol share
        assert lost == pytest.approx(result["profit"] + (1 - lp_share) * result["fees"], abs=1e-3)
        for share in np.geomspace(1e-7, 0.5, 40):
            sell, buy = share * pool.bal[0], share * pool.bal[1]
            assert pool.quote(sell, 0, 1) - sell * price <= 1e-6
            assert pool.quote(buy, 1, 0) * price - buy <= 1e-6


def test_fee_goes_where_the_contract_puts_it():
    v2 = UniswapV2([100.0, 100.0], 0.003, 1.0)
    v2.swap(10.0)
    assert v2.bal[0] == 110.0  # the whole input stays, fee included
    curve = StableSwap([100.0, 100.0], 100, 0.003, 0.5)
    gross = curve.out(10.0)
    got = curve.swap(10.0)
    assert got == pytest.approx(gross * 0.997)
    assert curve.bal[1] == pytest.approx(100 - got - 0.5 * 0.003 * gross)
