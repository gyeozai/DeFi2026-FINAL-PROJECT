"""The three pricing curves, written from their primary sources.

Coin 0 is USDC (the coin that depegs), the last coin is USDT (the numeraire), and a price is
always USDT per USDC. `A` is the whitepaper's amplification coefficient; a Curve contract
with n coins stores A * n**(n-1) instead, which is 2A for two coins.
"""
import copy

import numpy as np
from scipy.optimize import brentq


class Pool:
    fee_on = "input"  # which side of the trade the contract charges

    def __init__(self, balances, fee=0.0, lp_share=1.0):
        self.bal = np.array(balances, dtype=float)
        self.fee = fee            # charged to the trader
        self.lp_share = lp_share  # part of the fee that stays in the pool for LPs

    def out(self, dx, i=0, j=-1):
        """Coins j paid for dx coins i along the curve, before any fee."""
        raise NotImplementedError

    def spot(self, i=0, j=-1):
        """Marginal price: coins j per coin i, before any fee."""
        raise NotImplementedError

    def at_price(self, price):
        """Balances on the same curve once coin 0 trades at `price`."""
        raise NotImplementedError

    def swap(self, dx, i=0, j=-1):
        """Trade with the fee, update the balances and return the coins received."""
        if self.fee_on == "input":
            got = self.out(dx * (1 - self.fee), i, j)
            self.bal[i] += dx * (1 - self.fee * (1 - self.lp_share))
            self.bal[j] -= got
        else:
            gross = self.out(dx, i, j)
            got = gross * (1 - self.fee)
            self.bal[i] += dx
            self.bal[j] -= got + gross * self.fee * (1 - self.lp_share)
        return got

    def quote(self, dx, i=0, j=-1):
        """What `swap` would return, leaving the pool unchanged."""
        return copy.deepcopy(self).swap(dx, i, j)

    def value(self, price):
        """Value of a two-coin pool in USDT."""
        return self.bal[0] * price + self.bal[1]


class UniswapV2(Pool):
    """x y = k."""

    def out(self, dx, i=0, j=-1):
        x, y = self.bal[i], self.bal[j]
        return y * dx / (x + dx)

    def spot(self, i=0, j=-1):
        return self.bal[j] / self.bal[i]

    def at_price(self, price):
        k = self.bal[0] * self.bal[1]
        return np.array([np.sqrt(k / price), np.sqrt(k * price)])


class Weighted(Pool):
    """x^w y^(1-w) = k, where w is the weight of coin 0."""

    def __init__(self, balances, weight, fee=0.0, lp_share=1.0):
        super().__init__(balances, fee, lp_share)
        self.w = np.array([weight, 1 - weight])

    def out(self, dx, i=0, j=-1):
        # y (1 - (x / (x + dx))^(w_i/w_j)), written to stay exact for tiny trades
        return self.bal[j] * -np.expm1(-self.w[i] / self.w[j] * np.log1p(dx / self.bal[i]))

    def spot(self, i=0, j=-1):
        return (self.bal[j] / self.w[j]) / (self.bal[i] / self.w[i])

    def at_price(self, price):
        w, (x, y) = self.w[0], self.bal
        x_new = x**w * y ** (1 - w) * (w / ((1 - w) * price)) ** (1 - w)
        return np.array([x_new, price * x_new * (1 - w) / w])


class StableSwap(Pool):
    """A n^n sum(x) + D = A n^n D + D^(n+1) / (n^n prod(x)), for any number of coins."""

    fee_on = "output"

    def __init__(self, balances, A, fee=0.0, lp_share=1.0):
        super().__init__(balances, fee, lp_share)
        self.n = len(self.bal)
        self.a = A * self.n**self.n

    def D(self):
        """Pool size in coins at par, by the contract's Newton iteration."""
        n, a, total = self.n, self.a, self.bal.sum()
        D = total
        for _ in range(255):
            P = D * np.prod(D / (n * self.bal))
            new = (a * total + n * P) * D / ((a - 1) * D + (n + 1) * P)
            if abs(new - D) <= 1e-15 * D:
                break
            D = new
        return new

    def _P(self):
        D = self.D()
        return D * np.prod(D / (self.n * self.bal))

    def out(self, dx, i=0, j=-1):
        x = self.bal.copy()
        x[i] += dx
        others = np.delete(x, j)
        D = self.D()
        # y^2 + b y = c; the usual root loses digits when b > 0, so use its conjugate there
        b = others.sum() + D / self.a - D
        c = D * np.prod(D / (self.n * others)) * D / (self.n * self.a)
        root = np.sqrt(b * b + 4 * c)
        y = 2 * c / (b + root) if b > 0 else (root - b) / 2
        return self.bal[j] - y

    def spot(self, i=0, j=-1):
        P = self._P()
        return (self.a + P / self.bal[i]) / (self.a + P / self.bal[j])

    def at_prices(self, prices):
        """Balances on the same curve at which every coin trades at its price.

        With D = 1, tangency gives x_i = P c_i, where c_i = 1 / (m p_i - a) and
        P = (1 - a) / (1 - a sum(c)). The invariant fixes the one unknown left, solved here as
        exp(t) = m min(p) - a > 0 so that no digits are lost when A is large.
        """
        a, n = self.a, self.n
        r = np.asarray(prices, dtype=float) / np.min(prices)
        c = lambda t: 1 / (np.exp(t) * r + a * (r - 1))
        P = lambda t: (1 - a) / (1 - a * c(t).sum())

        def gap(t):
            p = P(t)
            if not 0 < p < np.inf:
                return 1e6  # outside the domain, on the side where P diverges
            return (n + 1) * np.log(p) + n * np.log(n) + np.log(c(t)).sum()

        t = brentq(gap, -60, 60, xtol=1e-15, rtol=1e-15)
        return self.D() * P(t) * c(t)

    def at_price(self, price):
        return self.at_prices([price, 1.0])
