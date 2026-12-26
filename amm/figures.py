"""Draw every figure of the report from results/, as PDF. One function per panel."""
import datetime as dt
import json
import pathlib

import matplotlib

matplotlib.use("pdf")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnnotationBbox, DrawingArea, HPacker, TextArea
from matplotlib.patches import Rectangle
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

from .setup import CFG, DEPEG, LARGE, NAMES, OVERLEAF, RESULTS, SMALL, load_csv, make

INK, SOFT, GRID, HOLD = "#191919", "#666666", "#e4e4e4", "#c4c4c4"
COLOR = {"v2": "#f47230", "curve": "#257de0", "bal80": "#00b894", "bal20": "#7ad9c4"}  # the mirror is a lighter step of 80/20
TINT = {"v2": "#fbd0b9", "curve": "#b6d5f8", "bal80": "#a6e6da", "bal20": "#d6f3ed"}
LABEL = {n: CFG["pools"][n]["label"] for n in NAMES}
FONTS = pathlib.Path(__file__).parent / "fonts"
COLUMN = 3.45  # width of an IEEE column, inches

for f in FONTS.glob("*.ttf"):
    font_manager.fontManager.addfont(f)
plt.rcParams.update({
    "font.family": "Source Sans 3", "font.size": 8, "mathtext.fontset": "custom", "mathtext.rm": "Source Sans 3",
    "mathtext.it": "Source Sans 3:italic", "mathtext.bf": "Source Sans 3:semibold", "pdf.fonttype": 42,
    "text.color": INK, "axes.labelcolor": SOFT, "axes.edgecolor": HOLD, "axes.linewidth": 0.6,
    "axes.titlesize": 8.5, "axes.titleweight": "semibold", "axes.titlelocation": "left", "axes.titlepad": 6,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "xtick.color": HOLD, "ytick.color": HOLD,
    "xtick.labelcolor": SOFT, "ytick.labelcolor": SOFT, "xtick.major.size": 3, "ytick.major.size": 0,
    "lines.linewidth": 1.7, "lines.solid_capstyle": "round", "lines.solid_joinstyle": "round",
})


# --- helpers --------------------------------------------------------------------------------------

def rows(name, **where):
    out = load_csv(RESULTS / f"{name}.csv")
    return [r for r in out if all(r[k] == str(v) for k, v in where.items())]


def column(data, key):
    return np.array([float(r[key]) for r in data])


def note(ax, x, y, text, color=None, dx=5, dy=0, ha="left", size=8, dash=None, weight="normal", ink=INK, box=False):
    """Text in ink next to the data, with a short key in the series colour when `color` is given."""
    parts = [TextArea(text, textprops={"size": size, "color": ink, "weight": weight, "linespacing": 1.15})]
    if color:
        key = DrawingArea(9, 6)
        key.add_artist(Line2D([0, 9], [3, 3], color=color, lw=2.2, ls=dash or "-", solid_capstyle="butt"))
        parts.insert(0, key)
    pack = HPacker(children=parts, pad=0, sep=3, align="center")
    ax.add_artist(AnnotationBbox(pack, (x, y), xybox=(dx, dy), xycoords="data", boxcoords="offset points",
                                 box_alignment=({"left": 0, "right": 1, "center": 0.5}[ha], 0.5), frameon=box,
                                 bboxprops={"fc": "white", "ec": "none"}, pad=0.1, annotation_clip=False))


def dot(ax, x, y, color, size=5.5, **kw):
    ax.plot([x], [y], "o", ms=size, color=color, mec="white", mew=1.0, zorder=5, clip_on=False, **kw)


def guide(ax, x=None, y=None):
    kw = {"color": SOFT, "lw": 0.9, "ls": (0, (5, 3)), "zorder": 1}
    ax.axvline(x, **kw) if x is not None else ax.axhline(y, **kw)


def log_axis(axis, ticks, fmt):
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_minor_locator(NullLocator())
    axis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))


def plain(v):
    return f"{v:,.0f}" if v >= 1 else f"{v:g}"


def legend(fig, names):
    """Line keys above the panels, in two rows if a narrow figure has four of them."""
    lines = [Line2D([], [], color=COLOR[n], lw=2.2, label=LABEL[n]) for n in names]
    ncols = 2 if len(names) == 4 and fig.get_size_inches()[0] < 4 else len(names)
    fig.legend(handles=lines, loc="outside upper left", ncols=ncols, frameon=False, fontsize=8,
               handlelength=1.1, handletextpad=0.5, columnspacing=1.6, borderaxespad=0.2)


def finish(fig, name):
    """Save without dates or program versions, so that a rerun gives the same file."""
    path = OVERLEAF / "figures" / f"{name}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"CreationDate": None, "Producer": None, "Creator": None})
    plt.close(fig)


# --- pricing curves -------------------------------------------------------------------------------

def reserve_curves(ax):
    for n in NAMES:
        pool = make(n)
        path = np.array([pool.at_price(q) for q in np.geomspace(1e-4, 1e4, 1500)]) / 1e6
        ax.plot(*path.T, color=COLOR[n], zorder=3 if n == "curve" else 2)
        dot(ax, *(pool.bal / 1e6), COLOR[n])
        if n != "curve":
            x, y = pool.bal / 1e6
            note(ax, x, y, f"{x:.0f} / {y:.0f}", dx=-6, dy=-6, ha="right")
    ax.set(xlim=(0, 14), ylim=(0, 10.5), xlabel="USDC in the pool (millions)", ylabel="USDT in the pool (millions)")


def price_path(ax):
    for n in NAMES:
        pool = make(n)
        q = np.linspace(1, 0.02, 1200)
        sold = np.array([pool.at_price(v)[0] - pool.bal[0] for v in q]) / 1e6
        ax.plot(sold, q, color=COLOR[n])
    guide(ax, y=DEPEG)
    note(ax, 6, DEPEG, f"{DEPEG:.2f}", dx=-1, dy=6, ha="right", ink=SOFT, size=8)
    ax.set(xlim=(0, 6), ylim=(0, 1.06), xlabel="USDC sold into the pool (millions)", ylabel="Price, USDT per USDC")


# --- traders --------------------------------------------------------------------------------------

SIZES = [1e-4, 1e-3, 1e-2, 5e-2, 3e-1]


def _size_axis(ax):
    ax.set_xscale("log")
    ax.set_xlim(1e-4, 0.3)
    log_axis(ax.xaxis, SIZES, lambda v: f"{100 * v:g}%")
    ax.set_xlabel("USDC sold, as a share of pool value")
    ax.grid(axis="x", visible=False)
    guide(ax, x=SMALL)
    guide(ax, x=LARGE)


def _sweep(ax, key, scale=1.0):
    for n in NAMES[:3]:
        d = rows("trading_sweep", pool=n)
        x, y, ok = column(d, "share"), scale * column(d, key), np.array([r["one_swap"] == "True" for r in d])
        ax.plot(x[ok], y[ok], color=COLOR[n])
        if not ok.all():
            ax.plot(x[~ok], y[~ok], color=COLOR[n], ls=(0, (1, 1.6)))
        for size in (SMALL, LARGE):
            dot(ax, size, scale * float(rows("trading", pool=n, share=size)[0][key]), COLOR[n])


def average_price(ax):
    _size_axis(ax)
    _sweep(ax, "avg_price")
    ax.set(ylim=(0.5, 1.10), ylabel="USDT per USDC, after the fee")
    note(ax, SMALL, 0.5, "small trade", dx=3, dy=7, ink=SOFT, size=8)
    note(ax, LARGE, 0.5, "large trade", dx=-3, dy=7, ink=SOFT, size=8, ha="right")
    for n, y in (("curve", 0.935), ("v2", 0.86), ("bal80", 0.785)):  # the three dots overlap, so list their values
        price = float(rows("trading", pool=n, share=SMALL)[0]["avg_price"])
        note(ax, SMALL, y, f"{price:.4f}", COLOR[n], dx=4, weight="semibold", size=8)
    for n, dx, dy, ha in (("curve", 5, 7, "left"), ("v2", 6, 3, "left"), ("bal80", -5, -6, "right")):
        y = float(rows("trading", pool=n, share=LARGE)[0]["avg_price"])
        note(ax, LARGE, y, f"{y:.4f}", dx=dx, dy=dy, ha=ha, weight="semibold", size=8)


def slippage(ax):
    _size_axis(ax)
    _sweep(ax, "slippage", 1e4)
    ax.set_yscale("log")
    ax.set(ylim=(0.007, 9000), ylabel="Slippage, basis points")
    log_axis(ax.yaxis, [0.01, 0.1, 1, 10, 100, 1000], plain)
    for n, dx, dy, ha in (("bal80", -5, 8, "right"), ("v2", 6, -8, "left"), ("curve", 6, -7, "left")):
        y = 1e4 * float(rows("trading", pool=n, share=LARGE)[0]["slippage"])
        note(ax, LARGE, y, f"{y:,.0f}", dx=dx, dy=dy, ha=ha, weight="semibold", size=8)


# --- liquidity providers --------------------------------------------------------------------------

def asset_ratio(ax):
    """Stacked bars of coin units, before and after the depeg."""
    height, y, ticks = 0.62, 0.0, []
    for n in NAMES:
        r = rows("depeg", pool=n, fee=CFG["fee"]["common"])[0]
        for when, key in (("before", "units0"), ("after", "units1")):
            usdc = 100 * float(r[key])
            ax.barh(y, usdc - 0.25, height, color=COLOR[n], alpha=1)
            ax.barh(y, 100 - usdc - 0.25, height, left=usdc + 0.25, color=TINT[n])
            ax.text(usdc - 1.8, y, f"{usdc:.0f}%", ha="right", va="center_baseline", size=8, color="white" if n == "curve" else INK,
                    weight="semibold" if when == "after" else "normal")
            ticks.append((y, when))
            y += 0.74
        ax.text(-0.215, y - 1.11, LABEL[n].replace(" ", "\n", 1), transform=ax.get_yaxis_transform(), ha="right", va="center",
                size=8.5, linespacing=1.05)
        y += 0.36
    ax.set_yticks([t for t, _ in ticks], [w for _, w in ticks], size=8)
    ax.set(ylim=(y - 0.7, -0.5), xlim=(0, 100), xlabel="Share of the pool, by units")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)


def coin_key(fig, x, y):
    w, h = fig.get_size_inches()
    for start, shade, text in ((0, "#7a7a7a", "USDC, the falling coin"), (1.5, "#d6d6d6", "USDT")):
        left = x + start / w
        fig.patches.append(Rectangle((left, y), 0.1 / w, 0.085 / h, transform=fig.transFigure, fc=shade, ec="none"))
        fig.text(left + 0.14 / w, y + 0.04 / h, text, size=8.5, va="center", color=INK)


def against_holding(ax):
    fee = CFG["fee"]["common"]
    guide(ax, x=DEPEG)
    for n in NAMES:
        d = rows("depeg_sweep", pool=n, fee=fee)
        ax.plot(column(d, "price"), 100 * column(d, "vs_hold"), color=COLOR[n])
    for n, dx, dy, ha in (("curve", -5, -8, "right"), ("v2", 5, 7, "left")):
        y = 100 * float(rows("depeg", pool=n, fee=fee)[0]["vs_hold"])
        dot(ax, DEPEG, y, COLOR[n])
        note(ax, DEPEG, y, f"\u2212{abs(y):.1f}%", weight="semibold", dx=dx, dy=dy, ha=ha)
    ax.set(xlim=(1.0, 0.5), ylim=(-32, 6), xlabel="Market price of USDC (falling to the right)", ylabel="LP against holding")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%".replace("-", "\u2212")))


def total_loss(ax):
    """What a holder loses anyway, plus what the pricing curve adds."""
    for k, n in enumerate(NAMES):
        r = rows("depeg", pool=n, fee=CFG["fee"]["common"])[0]
        market, total = -100 * float(r["market"]), -100 * float(r["total"])
        ax.barh(k, market - 0.03, 0.5, color=HOLD)
        ax.barh(k, total - market, 0.5, left=market + 0.03, color=COLOR[n])
        note(ax, total, k, f"\u2212{total:.1f}%", dx=4, weight="semibold")
    ax.set_yticks(range(len(NAMES)), [LABEL[n] for n in NAMES], size=8.5, color=INK)
    ax.set(ylim=(3.6, -0.6), xlim=(0, 13), xlabel="Loss at 0.88, share of the initial deposit")
    ax.set_xticks([0, 4, 8, 12])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.grid(axis="y", visible=False)
    ax.spines["left"].set_visible(False)
    note(ax, 6.2, 2.72, "lost by holders too", HOLD, dx=0)
    note(ax, 6.2, 3.24, "added by the curve", COLOR["curve"], dx=0)


# --- one curve, two bills -------------------------------------------------------------------------

def two_bills(ax, n, first):
    d, b = rows("tradeoff_bid_curves", pool=n), rows("tradeoff_bills", pool=n)[0]
    sold, price = column(d, "sold") / 1e6, column(d, "price")
    ax.fill_between(sold, price, 1, color=HOLD, lw=0)
    ax.fill_between(sold, DEPEG, price, color=COLOR[n], lw=0)
    ax.plot(sold, price, color=INK, lw=1.1)
    ax.set(xlim=(0, 4.6), ylim=(DEPEG, 1.004), xlabel="USDC sold (millions)")
    ax.set_yticks([0.88, 0.91, 0.94, 0.97, 1.00])
    ax.set_title(LABEL[n])
    k = lambda key: f"${float(b[key]) / 1e3:,.0f}k"
    if n == "curve":
        ax.annotate(f"sellers' bill {k('seller')}", (3.95, 0.985), (1.7, 0.968), size=8.5, color="white", va="center", ha="center",
                    arrowprops={"arrowstyle": "-", "color": INK, "lw": 0.8, "relpos": (1, 0.5), "shrinkA": 1, "shrinkB": 0})
        ax.text(2.0, 0.932, f"LPs' bill {k('lp')}", ha="center", va="center", size=10, color="white", weight="semibold")
        ax.text(2.0, 0.914, f"{float(b['sold']) / 1e6:.2f}M USDC sold", ha="center", va="center", size=8, color="white")
    else:
        x = sold[-1]
        note(ax, x * 0.30, 0.9825, f"sellers' bill {k('seller')}", HOLD, dx=22)
        note(ax, x * 0.30, 0.9075, f"LPs' bill {k('lp')}", COLOR[n], dx=22)
        note(ax, x * 0.30, 0.945, f"{float(b['sold']) / 1e6:.2f}M USDC sold", dx=22, ink=SOFT, size=8)
    if first:
        ax.set_ylabel("Price, USDT per USDC")
    else:
        ax.tick_params(labelleft=False)


# --- trade-off map --------------------------------------------------------------------------------

def tradeoff_map(ax):
    """What each setting costs traders at the peg and LPs after the depeg."""
    m = json.loads((RESULTS / "summary.json").read_text())["tradeoff"]["marks"]
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set(xlim=(0.004, 1500), ylim=(0.03, 14), xlabel="Slippage on a 1% sale at the peg, bp (left is cheaper)",
           ylabel=f"LP loss after a fall to {DEPEG:.2f}\n(lower is better)")
    log_axis(ax.xaxis, [0.01, 0.1, 1, 10, 100, 1000], plain)
    log_axis(ax.yaxis, [0.1, 1, 10], lambda v: f"{v:g}%")
    for family, n in (("curve", "curve"), ("weighted", "bal80")):
        d = rows("tradeoff_map", family=family)
        ax.plot(1e4 * column(d, "slippage"), 100 * column(d, "loss"), color=COLOR[n], zorder=3)
    for A, (dx, dy, ha) in {10000: (-4, -10, "left"), 1000: (0, -10, "left"), 100: (0, -10, "center"), 10: (-6, -5, "right")}.items():
        px, py = m[f"curve_{A}"]
        dot(ax, 1e4 * px, 100 * py, COLOR["curve"])
        note(ax, 1e4 * px, 100 * py, f"A = {A:,}" if A in (10, 10000) else f"{A:,}", dx=dx, dy=dy, ha=ha, size=8)
    dot(ax, 1e4 * m["v2"][0], 100 * m["v2"][1], COLOR["v2"], 7)
    note(ax, 1e4 * m["v2"][0], 100 * m["v2"][1], "Uniswap v2", dx=-7, dy=-3, ha="right", weight="semibold")
    dot(ax, 1e4 * m["bal80"][0], 100 * m["bal80"][1], COLOR["bal80"])
    note(ax, 1e4 * m["bal80"][0], 100 * m["bal80"][1], "Balancer\n80/20", dx=-7, dy=-9, ha="right", size=8)
    note(ax, 0.02, 1.35, "Curve", COLOR["curve"], dx=0, dy=0, weight="semibold")
    note(ax, 0.02, 0.72, "Balancer weights", COLOR["bal80"], dx=0, dy=0)


# --- after the depeg ------------------------------------------------------------------------------

def march():
    d = load_csv(RESULTS / "march2023.csv")
    t = [dt.datetime.fromisoformat(r["time_utc"].replace("Z", "+00:00")) for r in d]
    return d, t


def _days(ax, label=True):
    ax.xaxis.set_major_locator(mdates.DayLocator())
    narrow = ax.figure.get_size_inches()[0] < 5
    ax.xaxis.set_major_formatter(mdates.DateFormatter(("%-d Mar" if narrow else "%-d March") if label else ""))
    ax.set_xlim(dt.datetime(2023, 3, 10, tzinfo=dt.timezone.utc), dt.datetime(2023, 3, 15, tzinfo=dt.timezone.utc))
    ax.grid(axis="x", visible=False)


def real_quote(ax):
    """What the deployed 3pool contract offered for 20 million USDC."""
    d, t = march()
    _days(ax)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%-d"))
    ax.plot(t, column(d, "kraken"), color=INK, lw=1.2)
    ax.plot(t, column(d, "sale_20m"), color=COLOR["curve"])
    ax.set(ylim=(0, 1.08), ylabel="USDT per USDC", xlabel="March 2023 (UTC)")
    when = lambda day, hour: dt.datetime(2023, 3, day, hour, tzinfo=dt.timezone.utc)
    note(ax, when(13, 1), 0.60, "market price", INK, dx=0)
    note(ax, when(13, 1), 0.42, "3pool's price for\na 20M USDC sale", COLOR["curve"], dx=0)
    low = min(d, key=lambda r: float(r["sale_20m"]))
    y, x = float(low["sale_20m"]), t[d.index(low)]
    dot(ax, x, y, COLOR["curve"])
    note(ax, x, y, f"{y:.2f}", dx=6, dy=-6, weight="semibold")


# --- March 2023 -----------------------------------------------------------------------------------

def march_price(ax):
    d, t = march()
    _days(ax, False)
    ax.plot(t, column(d, "pool2"), color=COLOR["v2"], lw=1.3)
    ax.plot(t, column(d, "pool3"), color=COLOR["curve"], lw=1.3)
    ax.plot(t, column(d, "kraken"), color=INK, lw=0.9)
    ax.set(ylim=(0.855, 1.01), ylabel="USDT per USDC")
    when = lambda day, hour: dt.datetime(2023, 3, day, hour, tzinfo=dt.timezone.utc)
    note(ax, when(13, 0), 0.925, "Kraken", INK, dx=0, dy=0)
    note(ax, when(13, 0), 0.904, "Curve 3pool", COLOR["curve"], dx=0, dy=0)
    note(ax, when(13, 0), 0.883, "Uniswap v2 pair", COLOR["v2"], dx=0, dy=0)


def march_share(ax, last=False):
    d, t = march()
    _days(ax, last)
    for k, n in (("2", "v2"), ("3", "curve")):
        ax.plot(t, 100 * column(d, f"usdt{k}"), color=COLOR[n])
        ax.plot(t, 100 * column(d, f"usdt{k}_model"), color=INK, lw=0.9, ls=(0, (3, 2)))
    ax.set(ylim=(0, 60), ylabel="share of units")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    when = lambda day, hour: dt.datetime(2023, 3, day, hour, tzinfo=dt.timezone.utc)
    note(ax, when(12, 12), 50, "Uniswap v2 pair", COLOR["v2"], dx=0, dy=-10)
    note(ax, when(12, 12), 3, "Curve 3pool", COLOR["curve"], dx=0, dy=12)
    text = "model" if ax.figure.get_size_inches()[0] < 5 else "model, from Kraken's price alone"
    note(ax, when(13, 18), 26, text, INK, dash=(0, (2, 1)), dx=0, dy=0, size=8)


def march_lp(ax):
    d, t = march()
    _days(ax)
    for k, n in (("2", "v2"), ("3", "curve")):
        ax.plot(t, 100 * column(d, f"lp{k}"), color=COLOR[n])
        ax.plot(t, 100 * column(d, f"lp{k}_model"), color=INK, lw=0.9, ls=(0, (3, 2)))
    ax.set(ylim=(-6, 1.6), ylabel="against holding")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%".replace("-", "\u2212")))
    low, last = min(d, key=lambda r: float(r["lp3"])), d[-1]
    x, y = t[d.index(low)], 100 * float(low["lp3"])
    dot(ax, x, y, COLOR["curve"])
    note(ax, x, y, f"\u2212{abs(y):.1f}%", dx=-6, dy=-2, ha="right", weight="semibold")
    note(ax, t[-1], 100 * float(last["lp2"]), f"+{100 * float(last['lp2']):.2f}%", dx=4, weight="semibold")
    note(ax, t[-1], 100 * float(last["lp3"]), f"+{100 * float(last['lp3']):.2f}%", dx=4, dy=-3, weight="semibold")
    when = lambda day, hour: dt.datetime(2023, 3, day, hour, tzinfo=dt.timezone.utc)
    note(ax, when(12, 12), 0.72, "Uniswap v2 pair", COLOR["v2"], dx=0, dy=7)
    note(ax, when(12, 14), -1.8, "Curve 3pool", COLOR["curve"], dx=6, dy=-7)


# --- compositions ---------------------------------------------------------------------------------

def panels(name, draws, size, titles=(), keys=(), shape=None, **kw):
    """Lay out one or more panels, with one legend above them if `keys` names any pools."""
    shape = shape or (1, len(draws))
    fig, axes = plt.subplots(*shape, figsize=size, layout="constrained", squeeze=False, **kw)
    for ax, draw in zip(axes.flat, draws):
        draw(ax)
    for ax, title in zip(axes.flat, titles):
        ax.set_title(title)
    if keys:
        legend(fig, keys)
    finish(fig, name)


def stack(name, draws, height, titles, keys=(), **kw):
    """Panels on top of each other in one column of the report."""
    panels(name, draws, (COLUMN, height), titles, keys, shape=(len(draws), 1), **kw)


def assets(name, size):
    fig, ax = plt.subplots(figsize=size)
    fig.subplots_adjust(left=0.29, right=0.95, top=0.88, bottom=0.195)
    asset_ratio(ax)
    coin_key(fig, 0.29, 0.935)
    finish(fig, name)


def bills(name, pools, size):
    panels(name, [lambda ax, n=n, k=k: two_bills(ax, n, k == 0) for k, n in enumerate(pools)], size, sharey=True)


def run():
    stack("curves", (reserve_curves, price_path), 3.8, ("(a) Reserves on each curve", "(b) Pool price as USDC is sold in"), NAMES)
    stack("trader", (average_price, slippage), 4.1, ("(a) Average execution price", "(b) Slippage"), NAMES[:3])
    assets("assets", (COLUMN, 2.4))
    stack("lp", (against_holding, total_loss), 4.0, ("(a) LP position against holding", "(b) Total loss at 0.88"), NAMES)
    bills("bills", ("v2", "curve"), (COLUMN, 1.95))
    panels("map", (tradeoff_map,), (COLUMN, 2.3))
    panels("after", (real_quote,), (COLUMN, 1.95))
    stack("march", (march_price, march_share, march_lp), 4.2, (
        "(a) Price of USDC", "(b) USDT left in the pool", "(c) LP token against holding"), sharex=True)



if __name__ == "__main__":
    run()
