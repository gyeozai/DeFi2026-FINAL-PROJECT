"""Read the March 2023 depeg from Ethereum and store it as three small files.

Provenance only: the files this writes are kept next to it, so the project never
needs a node. Any archive node works; pass another URL as the first argument.

  chain_march2023.csv   Curve 3pool and the Uniswap v2 USDC/USDT pair, every 75 blocks (~15 min)
  contract_quotes.json  swap quotes returned by the deployed contracts, used as test vectors
  chain_facts.json      A, fees and LP fee growth on a few dates
"""
import csv
import datetime as dt
import json
import pathlib
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

NODE = sys.argv[1] if len(sys.argv) > 1 else "https://eth.drpc.org"
HERE = pathlib.Path(__file__).parent
FIRST, LAST, STEP = 16_793_950, 16_829_950, 75  # just outside 10 March 00:00 to 15 March 00:00 UTC
MARCH_2022, MARCH_10, MARCH_15 = 14_355_747, 16_794_061, 16_829_609  # last blocks before 00:00 UTC
SEPT_2020, NOV_2021 = 10_830_000, 13_580_000
DEC_2026 = 26_692_120  # 23 December 2026

MULTICALL = "0xcA11bde05977b3631167028862bE2a173976CA11"
THREEPOOL = "0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1C7"  # coins: 0 DAI, 1 USDC, 2 USDT
THREECRV = "0x6c3F90f043a72FA612cbac8115EE7e52BDe6E490"
RESERVES_POOL = "0x4f493B7dE8aAC7d55F71853688b1F7C8F0243C85"  # Strategic USD Reserves: 0 USDC, 1 USDT
V2_PAIR = "0x3041CbD36888bECc7bbCBc0045E3B1f144466f5f"  # 0 USDC, 1 USDT
V2_ROUTER = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"
BAL_VAULT = "0xBA12222222228d8Ba445958a75a0704d566BF2C8"
BAL_QUERIES = "0xE39B5e3B6D74016b2F6A9673D7d7493B6DF549d5"
BAL_POOL = "0x5c6Ee304399DBdB9C8Ef030aB642B10820DB8F56"  # 80BAL-20WETH
BAL_POOL_ID = "5c6ee304399dbdb9c8ef030ab642b10820db8f56000200000000000000000014"
USDC, USDT = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", "0xdAC17F958D2ee523a2206206994597C13D831ec7"
BAL, WETH = "0xba100000625a3754423978a60c9317c58a424e3D", "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"

# First four bytes of keccak-256 of each signature
SELECTOR = {
    "timestamp": "0f28c97d",     # getCurrentBlockTimestamp()
    "balances": "4903b0d1",      # balances(uint256)
    "A": "f446c1d0",             # A()
    "fee": "ddca3f43",           # fee()
    "admin_fee": "fee3f7f9",     # admin_fee()
    "off_peg": "8edfdd5f",       # offpeg_fee_multiplier()
    "virtual_price": "bb7b8b80",  # get_virtual_price()
    "supply": "18160ddd",        # totalSupply()
    "get_dy": "5e0d443f",        # get_dy(int128,int128,uint256)
    "reserves": "0902f1ac",      # getReserves()
    "amounts_out": "d06ca61f",   # getAmountsOut(uint256,address[])
    "pool_tokens": "f94d4668",   # getPoolTokens(bytes32)
    "weights": "f89f27ed",       # getNormalizedWeights()
    "swap_fee": "55c67628",      # getSwapFeePercentage()
    "query_swap": "e969f6b3",    # querySwap(SingleSwap,FundManagement)
}


def word(v):
    return (int(v, 16) if isinstance(v, str) else int(v)).to_bytes(32, "big")


def fn(name, *args):
    return bytes.fromhex(SELECTOR[name]) + b"".join(word(a) for a in args)


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    head = {"content-type": "application/json", "user-agent": "python-urllib"}
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(NODE, body, head), timeout=30) as r:
                reply = json.load(r)
            if "result" in reply:
                return reply["result"]
        except OSError:
            pass
        time.sleep(1 + attempt)
    raise SystemExit(f"node failed: {method} {params}")


def read(block, target, data):
    """One eth_call -> list of 32-byte words."""
    raw = rpc("eth_call", [{"to": target, "data": "0x" + data.hex()}, hex(block)])[2:]
    return [int(raw[i:i + 64], 16) for i in range(0, len(raw), 64)]


def multicall(block, calls):
    """Many calls in one, through Multicall3.aggregate3 -> list of lists of 32-byte words."""
    items = []
    for target, data in calls:
        pad = data + b"\0" * (-len(data) % 32)
        items.append(word(target) + word(0) + word(96) + word(len(data)) + pad)
    heads, at = b"", 32 * len(items)
    for it in items:
        heads += word(at)
        at += len(it)
    raw = read(block, MULTICALL, bytes.fromhex("82ad56cb") + word(32) + word(len(items)) + heads + b"".join(items))
    out = []
    for k in range(raw[1]):
        p = 2 + raw[2 + k] // 32
        q = p + raw[p + 1] // 32
        out.append(raw[q + 1:q + 1 + raw[q] // 32])
    return out


def snapshot(block):
    r = multicall(block, [
        (MULTICALL, fn("timestamp")),
        *[(THREEPOOL, fn("balances", i)) for i in range(3)],
        (THREEPOOL, fn("A")), (THREEPOOL, fn("fee")), (THREECRV, fn("supply")),
        (THREEPOOL, fn("get_dy", 1, 2, 10**9)),       # sell 1,000 USDC for USDT
        (THREEPOOL, fn("get_dy", 1, 2, 20 * 10**12)),  # sell 20,000,000 USDC for USDT
        (V2_PAIR, fn("reserves")), (V2_PAIR, fn("supply")),
    ])
    stamp = dt.datetime.fromtimestamp(r[0][0], dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [block, stamp, r[1][0] / 1e18, r[2][0] / 1e6, r[3][0] / 1e6, r[4][0], r[5][0] / 1e10,
            r[6][0] / 1e18, r[7][0] / 1e9, r[8][0] / 2e13, r[9][0] / 1e6, r[9][1] / 1e6, r[10][0] / 1e12]


def ask(block, sizes, call):
    """Quote every (i, j, dx) in `sizes`; the amount out is the last word returned."""
    replies = multicall(block, [call(i, j, dx) for i, j, dx in sizes])
    return [[i, j, dx, w[-1]] for (i, j, dx), w in zip(sizes, replies)]


def quotes(block):
    """State and quotes of three contracts at one block, as raw integers."""
    r = multicall(block, [*[(THREEPOOL, fn("balances", i)) for i in range(3)], (THREEPOOL, fn("A")),
                          (THREEPOOL, fn("fee")), (V2_PAIR, fn("reserves")),
                          (BAL_VAULT, fn("pool_tokens", BAL_POOL_ID)), (BAL_POOL, fn("weights")),
                          (BAL_POOL, fn("swap_fee"))])
    three, v2, bal = [w[0] for w in r[:3]], r[5][:2], r[6][-2:]
    v2_path, bal_path = [(USDC, USDT), (USDT, USDC)], [(BAL, WETH), (WETH, BAL)]
    return {
        "block": block,
        "threepool": {"balances": three, "A": r[3][0], "fee_1e10": r[4][0], "quotes": ask(
            block, [(i, j, int(three[i] * s)) for i, j in [(1, 2), (2, 1), (0, 2), (2, 0)] for s in (1e-5, 1e-3, 1e-2, 1e-1)],
            lambda i, j, dx: (THREEPOOL, fn("get_dy", i, j, dx)))},
        "uniswap_v2": {"reserves": v2, "quotes": ask(
            block, [(i, 1 - i, int(v2[i] * s)) for i in (0, 1) for s in (1e-5, 1e-3, 1e-2, 1e-1, 1.0)],
            lambda i, j, dx: (V2_ROUTER, fn("amounts_out", dx, 64, 2, *v2_path[i])))},
        "balancer_80_20": {"balances": bal, "weights_1e18": r[7][-2:], "fee_1e18": r[8][0], "quotes": ask(
            block, [(i, 1 - i, int(bal[i] * s)) for i in (0, 1) for s in (1e-5, 1e-3, 1e-2, 1e-1, 0.29)],
            lambda i, j, dx: (BAL_QUERIES, fn("query_swap", 160, 0, 0, 0, 0, BAL_POOL_ID, 0, *bal_path[i], dx, 192, 0)))},
    }


def reserves_pool(block):
    r = multicall(block, [(RESERVES_POOL, fn("balances", 0)), (RESERVES_POOL, fn("balances", 1)),
                          *[(RESERVES_POOL, fn(k)) for k in ("A", "fee", "admin_fee", "off_peg")]])
    b = [r[0][0], r[1][0]]
    return {"block": block, "balances": b, "A": r[2][0], "fee_1e10": r[3][0], "admin_fee_1e10": r[4][0],
            "off_peg_1e10": r[5][0], "quotes": ask(
                block, [(i, 1 - i, int(b[i] * s)) for i in (0, 1) for s in (1e-5, 1e-3, 1e-2, 1e-1, 0.5)],
                lambda i, j, dx: (RESERVES_POOL, fn("get_dy", i, j, dx)))}


def fact(block):
    get = lambda target, name: read(block, target, fn(name))
    when = int(rpc("eth_getBlockByNumber", [hex(block), False])["timestamp"], 16)
    out = {"block": block, "time_utc": dt.datetime.fromtimestamp(when, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "threepool_A": get(THREEPOOL, "A")[0], "threepool_fee": get(THREEPOOL, "fee")[0] / 1e10,
           "threepool_admin_share": get(THREEPOOL, "admin_fee")[0] / 1e10,
           "threepool_virtual_price": get(THREEPOOL, "virtual_price")[0] / 1e18}
    x, y = get(V2_PAIR, "reserves")[:2]
    out["v2_sqrt_k_per_lp"] = (x * y) ** 0.5 / get(V2_PAIR, "supply")[0]
    return out


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(snapshot, range(FIRST, LAST + 1, STEP)))
        thinnest = min(rows, key=lambda r: r[4] / sum(r[2:5]))[0]
        chosen = sorted({FIRST, 16_801_000, thinnest, 16_806_000, 16_816_000, LAST})
        vectors = list(pool.map(quotes, chosen))
        facts = list(pool.map(fact, [SEPT_2020, NOV_2021, MARCH_2022, MARCH_10, MARCH_15, DEC_2026]))
    with open(HERE / "chain_march2023.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["block", "time_utc", "threepool_dai", "threepool_usdc", "threepool_usdt", "threepool_A",
                    "threepool_fee", "threepool_lp_supply", "threepool_price_1k", "threepool_price_20m",
                    "v2_usdc", "v2_usdt", "v2_lp_supply"])
        w.writerows(rows)
    (HERE / "contract_quotes.json").write_text(json.dumps(
        {"march_2023": vectors, "usdc_usdt_pool": reserves_pool(DEC_2026)}, indent=1) + "\n")
    (HERE / "chain_facts.json").write_text(json.dumps(facts, indent=1) + "\n")
    print(f"{len(rows)} snapshots; quotes at blocks {chosen}; {len(facts)} dated facts")
