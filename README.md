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
├── DeFi_Final.pdf          the assignment, in Chinese; this project is Topic A
├── run_all.sh              the one command that reproduces all results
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
│   └── figures.py          draws the figures
├── data/                   Kraken prices and Ethereum pool states, with their download scripts
├── results/                output of each experiment, named after its file in amm/
│   ├── summary.json        the numbers behind the report's text and tables
│   └── figures/            the report's figures
└── tests/                  checks of the models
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

The run takes under a minute and needs no network connection.
