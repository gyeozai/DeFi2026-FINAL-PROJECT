# Topic A@DeFi 2026: Slippage and LP Profit and Loss in Uniswap v2, Curve, and Balancer

Code and data for the report, [R15922176_report.pdf](R15922176_report.pdf).

## Problem

- **Requirement 1:** How does each of the three pools (Uniswap v2, Curve StableSwap, Balancer Weighted Pool) set its price, and what is it suited for?
- **Requirement 2:** What do a small and a large trade cost in each pool when all three start with the same price, value and fee?
- **Requirement 3:** When one coin loses its peg and arbitrage moves the pools to its new price, what is left in each pool, and how do its liquidity providers (LPs) fare against simply holding the coins?
- **Bonus:** Who bears the loss of a depeg, what happens to trading and fees afterwards, and do the answers hold up against real contracts, the USDC depeg of March 2023 and other assumptions?

## Folder structure

```
├── R15922176_report.pdf    the report
├── run_all.sh              the one command that reproduces everything
├── requirements.txt        Python packages, pinned
├── config.yaml             every parameter, with its source
├── amm/                    the code
│   ├── pools.py            Requirement 1: pricing formulas
│   ├── trading.py          Requirement 2: small and large trades
│   ├── arbitrage.py        Requirement 3: arbitrage and LP positions
│   ├── depeg.py            Requirement 3: the depeg scenario
│   ├── tradeoff.py         Bonus 1: how sellers and LPs share the loss
│   ├── aftermath.py        Bonus 2: trading and fees after the depeg
│   ├── march2023.py        Bonus 3: the real depeg of March 2023
│   ├── validation.py       Bonus 4: checks against contracts and published examples
│   ├── sensitivity.py      Bonus 4: changed assumptions
│   ├── figures.py          draws the figures
│   └── tex.py              writes the numbers and tables for LaTeX
├── data/                   Kraken prices and Ethereum pool states, with their download scripts
├── results/                output of each experiment, named after its file in amm/
├── overleaf/               LaTeX source of the report, with its generated tables and figures
└── tests/                  checks of the models and of the report
```

## Reproduce

You need Python 3.12 and bash: Linux, macOS, or Windows with WSL. Tested on Ubuntu 24.04 in WSL.

```bash
git clone https://github.com/gyeozai/DeFi2026-FINAL-PROJECT.git
cd DeFi2026-FINAL-PROJECT
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
./run_all.sh
```

The run takes under a minute and needs no network connection. To build the PDF, upload `overleaf.zip`, which the run creates, to [Overleaf](https://www.overleaf.com) and compile it with pdfLaTeX.
