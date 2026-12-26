"""Turn results/summary.json into LaTeX: every number that the report quotes, and its data tables.

The report's source never contains a typed result. It says \\val{key} and the value comes from
numbers.tex, so rerunning the project updates every number at once.
"""
import datetime as dt
import json

from .setup import CFG, DEPEG, FEE, LARGE, NAMES, RESULTS, SMALL, TVL, make

OUT = RESULTS / "tables"


def num(v, digits=0):
    return f"{v:,.{digits}f}"


def pct(v, digits=1):
    return num(100 * v, digits)


def bp(v, digits=0):
    return num(1e4 * v, digits)


def minus(text):
    return "$-$" + text


def power(v):
    """1.6e-07 -> 1.6 x 10^-7, kept on one line."""
    mantissa, exponent = f"{v:.1e}".split("e")
    return rf"\mbox{{${mantissa}\times10^{{{int(exponent)}}}$}}"


def clock(stamp):
    """Nearest minute of an ISO time stamp."""
    when = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")) + dt.timedelta(seconds=30)
    return when.strftime("%H:%M")


def values(s):
    t, d, e, b = s["trading"], s["depeg"]["fee"], s["sensitivity"]["cases"], s["tradeoff"]
    a, m, v = s["aftermath"], s["march2023"], s["validation"]
    curve, marks, steps = d["curve"], b["marks"], e["Fall in 200 steps"]
    out = {"fee": pct(FEE, 2), "price": num(DEPEG, 2), "tvl-m": num(TVL / 1e6), "small-pct": pct(SMALL, 1),
           "large-pct": pct(LARGE, 0), "small-usdc": num(SMALL * TVL), "large-usdc": num(LARGE * TVL),
           "A": num(CFG["pools"]["curve"]["A"]), "A-contract": num(2 * CFG["pools"]["curve"]["A"])}
    for n in NAMES:
        r = d[n]
        out |= {
            f"slip-small-{n}": bp(t["small"][n]["slippage"], 1 if n == "curve" else 0),
            f"slip-large-{n}": bp(t["large"][n]["slippage"]), f"out-large-{n}": num(t["large"][n]["usdt_out"]),
            f"units-before-{n}": pct(r["units0"], 0), f"units-after-{n}": pct(r["units1"], 0),
            f"loss-{n}": pct(-r["vs_hold"], 1 if n == "curve" else 2), f"total-{n}": pct(-r["total"]),
            f"after-large-{n}": bp(a["after"][n]["large"]),
            f"turnover-{n}": num(a["break_even"][n]["turnover"], 0 if n == "curve" else 1),
        }
    out |= {
        "cost-large-bal80": pct(t["large"]["bal80"]["cost"], 0), "cap-bal80": pct(t["cap"]["bal80"], 0),
        "pool-price-low": num(min(r["pool_price"] for r in d.values()), 4),
        "pool-price-high": num(max(r["pool_price"] for r in d.values()), 4),
        "paid-curve": num((curve["y0"] - curve["y1"]) / 1e6, 2),
        "avg-fall-curve": num((curve["y0"] - curve["y1"]) / curve["net_sold"], 2),
        "loss-ratio-v2": num(curve["vs_hold"] / d["v2"]["vs_hold"]),
        "loss-ratio-bal80": num(curve["vs_hold"] / d["bal80"]["vs_hold"]),
        "deep-curve": pct(e["USDC at 0.50"]["loss_curve"], 0), "deep-v2": pct(e["USDC at 0.50"]["loss_v2"]),
        "loss-steps-curve": pct(steps["loss_curve"], 2), "arb-steps": pct(steps["arb_curve"], 2),
        "arb-jump": pct(e["Base case"]["arb_curve"]),
        # Bonus 1
        "cents-seller-curve": pct(1 - b["bills"]["curve"]["avg_price"]), "cents-seller-v2": pct(1 - b["bills"]["v2"]["avg_price"]),
        "sold-ratio": num(b["bills"]["curve"]["sold"] / b["bills"]["v2"]["sold"]), "line-cross": num(b["line_cross"], 2),
        "probe-pct": pct(b["probe"], 0), "ceiling": pct(s["depeg"]["cap"]),
        "map-loss-100": pct(marks["curve_100"][1]), "map-loss-1000": pct(marks["curve_1000"][1]),
        # Bonus 2
        "size-cross": pct(a["size_cross"]), "price-large": num(a["price_large"], 2), "half-fee": pct(a["half_loss_fee"]),
        "turnover-3pool": num(a["break_even_3pool"]), "chain-fee": pct(m["fee"], 2),
        "year-3pool": pct(a["lp_growth"]["3pool"]["year"], 2),
        "years-lost": num(-m["trough"]["lp3"] / a["lp_growth"]["3pool"]["year"]),
        "sale-first": num(m["first"]["sale_20m"], 2), "sale-thin": num(m["thinnest"]["sale_20m"], 2),
        "thin-time": clock(m["thinnest"]["time_utc"]), "thin-price": num(m["thinnest"]["kraken"], 2),
        # Bonus 3
        "trades": num(m["kraken_trades"]), "kraken-low": num(m["kraken_low_vwap"], 3),
        "gap3": pct(m["gap3"]["median"], 2), "gap2": pct(m["gap2"]["median"], 2),
        "usdt-first": pct(m["first"]["usdt3"], 0), "usdt-low": pct(m["thinnest"]["usdt3"]),
        "usdt2-first": pct(m["first"]["usdt2"], 0), "usdt2-low": pct(m["thinnest"]["usdt2"], 0),
        "error-share": pct(m["stress_error"]["usdt3"]), "share-per-bp": pct(m["share_per_bp"], 0),
        "trough-time": clock(m["trough"]["time_utc"]), "trough-price": num(m["trough"]["kraken"], 3),
        "trough-lp3": pct(-m["trough"]["lp3"], 2), "trough-lp3-model": pct(-m["trough"]["lp3_model"], 2),
        "trough-lp2": pct(m["trough"]["lp2"], 2), "trough-lp2-model": pct(-m["trough"]["lp2_model"], 2),
        "error-lp2-fees": pct(m["worst_with_fees"]["lp2"], 2),
        # Bonus 4
        "quotes": num(v["quotes"]), "gap-live": power(max(v["gap"].values())),
    }
    return out


def tabular(spec, head, body, width=None):
    """`head` and `body` are lists of rows; a row is a list of cells or a finished line of LaTeX.

    With a `width`, the columns are spread evenly over it.
    """
    line = lambda r: r if isinstance(r, str) else " & ".join(r) + r" \\"
    name, start = ("tabular*", rf"{{{width}}}{{@{{\extracolsep{{\fill}}}}{spec}}}") if width else ("tabular", rf"{{@{{}}{spec}}}")
    return "\n".join([rf"\begin{{{name}}}{start}", r"\toprule", *map(line, head), r"\midrule", *map(line, body),
                      r"\bottomrule", rf"\end{{{name}}}%"]) + "\n"


FOUR_POOLS = [r" & Uniswap & & \multicolumn{2}{c@{}}{Balancer} \\", r"\cmidrule(l){4-5}", ["", "v2", "Curve", "80/20", "20/80"]]


def tables(s):
    t, d, a = s["trading"], s["depeg"]["fee"], s["aftermath"]
    label = {n: CFG["pools"][n]["label"] for n in NAMES}
    each = lambda f: [f(n) for n in NAMES]
    pools = {n: make(n) for n in NAMES}
    out = {"tab_start": tabular("lrrrr@{}", FOUR_POOLS, [
        ["USDC, $x$"] + each(lambda n: num(pools[n].bal[0])),
        ["USDT, $y$"] + each(lambda n: num(pools[n].bal[1])),
        ["Price $P$"] + each(lambda n: num(pools[n].spot(), 4)),
    ])}

    def block(size, title):
        rows = [rf"\multicolumn{{5}}{{@{{}}l}}{{\textit{{{title}}}}} \\"]
        for n in NAMES:
            r = t[size][n]
            rows.append([label[n], num(r["usdt_out"]), num(r["avg_price"], 4), bp(r["slippage"], 1), bp(r["cost"], 1)])
        return rows
    out["tab_trades"] = tabular(
        "lrrrr@{}", [["", "USDT", "Average", "Slippage", "Cost with"], ["", "received", "price", "(bp)", "fee (bp)"]],
        block("small", f"Small trade: {num(SMALL * TVL)} USDC") + [r"\addlinespace"]
        + block("large", f"Large trade: {num(LARGE * TVL)} USDC"))

    arrow = lambda x, y: rf"{pct(x, 0)} $\to$ {pct(y, 0)}"
    out["tab_depeg"] = tabular("lrrrr@{}", FOUR_POOLS, [
        [r"USDC, \% of units"] + each(lambda n: arrow(d[n]["units0"], d[n]["units1"])),
        [r"USDC, \% of value"] + each(lambda n: arrow(d[n]["worth0"], d[n]["worth1"])),
        ["USDC after (M)"] + each(lambda n: num(d[n]["x1"] / 1e6, 2)),
        ["USDT after (M)"] + each(lambda n: num(d[n]["y1"] / 1e6, 2)),
        ["Pool price after"] + each(lambda n: num(d[n]["pool_price"], 4)),
        ["Arbitrage profit (k USDT)"] + each(lambda n: num(d[n]["profit"] / 1e3, 1)),
        r"\addlinespace",
        ["If held (M USDT)"] + each(lambda n: num(d[n]["hold"] / 1e6, 3)),
        ["LP position (M USDT)"] + each(lambda n: num(d[n]["value"] / 1e6, 3)),
        [r"\textbf{LP against holding}"] + each(lambda n: rf"\textbf{{{minus(pct(-d[n]['vs_hold'], 2))}\%}}"),
        [r"\textbf{LP, total change}"] + each(lambda n: rf"\textbf{{{minus(pct(-d[n]['total'], 2))}\%}}"),
    ])

    three = ["v2", "curve", "bal80"]
    usual, repay, grown, real = CFG["fee"]["typical"], a["break_even"], a["lp_growth"], pct(s["march2023"]["fee"], 2)
    income = lambda when: [pct(grown["v2"][when], 2) + r"\%", pct(grown["3pool"][when], 2) + r"\%", "--"]
    out["tab_fees"] = tabular("lrrr@{}", [["", "Uniswap", "", "Balancer"], ["", "v2", "Curve", "80/20"]], [
        ["Usual fee"] + [pct(usual[n][0], 2) + r"\%" for n in three],
        ["LPs' share of it"] + [pct(usual[n][0] * usual[n][1], 2) + r"\%" for n in three],
        [f"LP loss at {DEPEG:.2f} (k USDT)"] + [num(repay[n]["loss_usd"] / 1e3) for n in three],
        [r"\textbf{Volume that repays it}"] + [rf"\textbf{{{num(repay[n]['turnover'], 0 if n == 'curve' else 1)}}}" for n in three],
        [rf"\quad at 3pool's fee of {real}\%", "--", num(a["break_even_3pool"]), "--"],
        r"\addlinespace",
        [r"\textit{Fees that real LPs earned}", r"\textit{v2 pair}", r"\textit{3pool}", ""],
        [r"\quad year to 10 March 2023"] + income("year"),
        [r"\quad 10 to 15 March 2023"] + income("five_days"),
    ], width=r"0.92\columnwidth")

    # Sensitivity: cells equal to the base case are grey so that the changes stand out
    cases, base = s["sensitivity"]["cases"], s["sensitivity"]["cases"]["Base case"]
    shown = {"Base case": "Base case", "A = 10": "$A=10$", "A = 1,000": "$A=1{,}000$", "A = 10,000": "$A=10{,}000$",
             "Weights 60/40": "Weights 60/40", "Weights 95/5": "Weights 95/5", "USDC at 0.99": "USDC at 0.99",
             "USDC at 0.95": "USDC at 0.95", "USDC at 0.70": "USDC at 0.70", "USDC at 0.50": "USDC at 0.50",
             "No fees": "No fees", "Typical fees": "Usual fees", "Fall in 200 steps": "200 small steps"}
    body = []
    for name, title in shown.items():
        row = [title]
        for key in ("slip_curve", "slip_v2", "slip_bal80", "loss_curve", "loss_v2", "loss_bal80"):
            show = (lambda v: bp(v, 1 if key == "slip_curve" else 0)) if key.startswith("slip") else (lambda v: pct(v, 2))
            text = show(cases[name][key])
            row.append(text if name == "Base case" or text != show(base[key]) else rf"\textcolor{{faint}}{{{text}}}")
        assert cases[name]["traders"] and cases[name]["lps"]  # the text says that both rankings hold in every row
        body.append(row)
    out["tab_sensitivity"] = tabular(
        "lrrrrrr@{}", [rf" & \multicolumn{{3}}{{c}}{{Slippage, {pct(LARGE, 0)}\% sale (bp)}} & \multicolumn{{3}}{{c@{{}}}}{{LP loss (\%)}} \\",
                          r"\cmidrule(lr){2-4}\cmidrule(l){5-7}", ["", "Curve", "v2", "80/20", "Curve", "v2", "80/20"]], body)
    return out


def run():
    s = json.loads((RESULTS / "summary.json").read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    head = "% Written by amm/tex.py from results/summary.json. Do not edit: ./run_all.sh overwrites it.\n"
    (OUT / "numbers.tex").write_text(head + "".join(f"\\defval{{{k}}}{{{v}}}\n" for k, v in values(s).items()))
    for name, text in tables(s).items():
        (OUT / f"{name}.tex").write_text(head + text)


if __name__ == "__main__":
    run()
