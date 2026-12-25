"""Reproduce every computed number in the report. Run from the code folder:
python3 analysis.py   ->  prints the results and writes ../data/results.json"""
import csv
import json
from pathlib import Path

import numpy as np
from scipy import stats

DATA = Path(__file__).resolve().parent.parent / "data"
out = {}


def table(name):
    with open(DATA / name) as f:
        return list(csv.DictReader(f))


def col(rows, key):
    return np.array([float(r[key]) for r in rows])


# dashboard readings and published estimates, saved with date and source
par = {r["name"]: float(r["value"]) for r in table("parameters.csv")}


# --- 1. redemption arbitrage (Section 3) -------------------------------
def max_price(fee, days, value, loss, slip=5e-4, trade=1e-4, rate=0.05,
              gas=100, units=1e7):
    pay = (1 - fee) * (1 - loss) * value - gas / units
    return pay / ((1 + slip + trade) * (1 + rate * days / 365))


def profit(fee, days, value, loss, price=0.98, slip=5e-4, trade=1e-4,
           rate=0.05, gas=100, units=1e7):
    cost = units * price * (1 + slip + trade)
    pay = units * (1 - fee) * (1 - loss) * value
    return pay - cost * (1 + rate * days / 365) - gas


# Two separate scenarios: only the redeemed coin trades at 0.98, every other
# price stays at its value on 2026-12-24 (six decimals, not rounded further).
V_USDC, V_USDT = par["usdc_usd"], par["usdt_usd"]
paths = {"USDC standard": (0, par["usdc_settlement_days"], 1),
         "USDC express": (par["fee_usdc_express"], 0, 1),
         "USDe to USDC": (par["fee_usde_to_usdc"], 0, V_USDC),
         "USDe to USDT": (par["fee_usde_to_usdt"], 0, V_USDT),
         # stress test: USDe and the USDC received both trade at 0.98
         "USDe to USDC, both at 0.98": (par["fee_usde_to_usdc"], 0, 0.98)}
out["arbitrage"] = {
    k: {"profit": [round(profit(*v, e)) for e in (0, .01, .02)],
        "break_even_price": max_price(*v, 0),
        "break_even_bp": round((1 - max_price(*v, 0)) * 1e4, 1)}
    for k, v in paths.items()}
out["USDe break-even price if USDC is 0.863"] = max_price(0, 0, 0.863, 0)

# capital needed to absorb the April 2026 redemptions of six days
daily = par["april_redemption"] / 6
out["arbitrage capital"] = {"per day": daily, "settled in 6 hours": daily / 4,
                            "settled in 3 days": daily * 3}

# --- 2. funding rate at which total yield turns negative (Section 5) ------
kinds = ("lending", "stablecoin", "institutional", "rwa")
total = sum(par[f"{k}_assets"] for k in kinds)
y = sum(par[f"{k}_assets"] * par[f"{k}_yield"] for k in kinds) / total
w = par["hedged_assets"] / (par["hedged_assets"] + total)
out["funding"] = {
    "hedged share": w, "other yield": y,
    "threshold": {n: -(1 - x) * y / x
                  for n, x in (("now", w), ("w=0.5", .5), ("w=0.9", .9))},
    "days covered at -20%": par["reserve_fund"]
    / (par["hedged_assets"] * .20 / 365)}

# --- 3a. three stress events (Section 4, Table 6) -------------------------
a, b = table("usdc_2023_hourly.csv"), table("usde_2025_hourly.csv")
out["events"] = {
    name: {"lowest trade": col(rows, f"{key}_low").min(),
           "lowest close": col(rows, f"{key}_close").min(),
           "hours closed below 0.99":
               int((col(rows, f"{key}_close") < .99).sum()),
           "hours": len(rows)}
    for name, rows, key in (("USDC 2023, Bitstamp", a, "bitstamp_usdcusd"),
                            ("USDe 2025, Binance", b, "binance_usdeusdt"),
                            ("USDe 2025, Curve", b, "curve_usdeusdc"))}
low = {k: col(b, f"{k}_low") for k in ("binance_usdeusdt", "curve_usdeusdc")}
i = int(low["binance_usdeusdt"].argmin())
out["events"]["USDe 2025, same hour"] = {
    "Binance": low["binance_usdeusdt"][i], "Curve": low["curve_usdeusdc"][i],
    "difference, percentage points":
        100 * (low["curve_usdeusdc"][i] - low["binance_usdeusdt"][i]),
    "hours after Binance low until Curve low":
        int(low["curve_usdeusdc"].argmin()) - i,
    "Binance hours traded below 0.99":
        int((low["binance_usdeusdt"] < .99).sum())}
# the same 100-hour window as the USDC event: the 70 hours after the main sample
later = table("usde_2025_hourly_extended.csv")
close = np.concatenate([col(b, "binance_usdeusdt_close"),
                        col(later, "binance_usdeusdt_close")])
out["events"]["USDe 2025, Binance, 100 hours"] = {
    "hours": len(close), "hours closed below 0.99": int((close < 0.99).sum()),
    "lowest close after hour 30": close[30:].min()}
out["events"]["USDe 2026, Binance"] = {"lowest trade": col(
    table("usde_2026_daily_low.csv"), "binance_usdeusdt_low").min()}

# --- 3b. redemption size against discount (Section 4) ----------------------
# 449 daily records -> 448 daily changes -> 447 after dropping one outlier.
# Supply is stored in whole millions; a change of zero counts as "no net
# redemption". Bins exclude the lower and include the upper bound.
rows = table("usde_daily.csv")
supply, price = col(rows, "supply_million"), col(rows, "price_usd")
dates = [r["date"] for r in rows]
red = -(supply[1:] / supply[:-1] - 1) * 100
disc = (1 - price[1:]) * 1e4
keep = np.array([d != "2026-02-02" for d in dates[1:]])


def newey_west(x, y, lags=7):
    X = np.c_[np.ones(len(x)), x]
    b = np.linalg.solve(X.T @ X, X.T @ y)
    e = y - X @ b
    Z = X * e[:, None]
    S = Z.T @ Z
    for j in range(1, lags + 1):
        G = Z[j:].T @ Z[:-j]
        S += (1 - j / (lags + 1)) * (G + G.T)
    V = np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(V @ S @ V))
    r2 = 1 - e @ e / ((y - y.mean()) @ (y - y.mean()))
    return b, se, r2


reg = {}
for name, m in (("all", keep | True), ("without outlier", keep)):
    b, se, r2 = newey_west(red[m], disc[m])
    reg[name] = {"n": int(m.sum()), "const": b[0], "slope": b[1],
                 "se": se[1], "t": b[1] / se[1], "r2": r2,
                 "ci": [b[1] - 1.96 * se[1], b[1] + 1.96 * se[1]],
                 "spearman": stats.spearmanr(red[m], disc[m]).statistic}
bins = {}
for lo, hi in ((-99, 0), (0, 1), (1, 3), (3, 99)):
    m = keep & (red > lo) & (red <= hi)
    bins[f"({lo},{hi}]"] = [int(m.sum()), disc[m].mean(),
                            float(np.median(disc[m])), disc[m].max()]
out["regression"] = reg
out["sample"] = {"daily records": len(dates), "daily changes": len(red),
                 "main regression": int(keep.sum())}

# effect of storing supply in whole millions: add back a random remainder
rng = np.random.default_rng(1)
sim = []
for _ in range(3000):
    s = supply + rng.uniform(-.5, .5, len(supply))
    r = (-(s[1:] / s[:-1] - 1) * 100)[keep]
    sim.append([np.polyfit(r, disc[keep], 1)[0], (r <= 0).sum(),
                ((r > 0) & (r <= 1)).sum(), ((r > 1) & (r <= 3)).sum(),
                (r > 3).sum()])
sim = np.array(sim)
out["rounding"] = {"days with zero change": int((red[keep] == 0).sum()),
                   "slope range": [sim[:, 0].min(), sim[:, 0].max()],
                   "days per bin, min": sim[:, 1:].min(0),
                   "days per bin, max": sim[:, 1:].max(0)}
out["bins"] = bins
out["discount"] = {"median": float(np.median(disc[keep])),
                   "p95": np.percentile(disc[keep], 95)}

# --- 4. rolling net redemptions (Section 7) ----------------------------
roll = {}
for k in (1, 3, 7, 30):
    r = -(supply[k:] / supply[:-k] - 1) * 100
    i = int(r.argmax())
    roll[k] = {"max": r[i], "from": dates[i], "to": dates[i + k],
               "p99": np.percentile(r, 99)}
out["rolling"] = roll
out["multiple of the committee's stress value"] = {
    k: roll[k]["max"] / par[f"usde_stress_p99_{k}d"] for k in (3, 7)}

# --- 5. implied loss of USDC with USDT as control (Section 6) ------------
rows = table("usdc_2023_hourly.csv")
t = col(rows, "timestamp")
usdt = col(rows, "bitstamp_usdtusd_close")
venue = {"Bitstamp": col(rows, "bitstamp_usdcusd_close"),
         "Bitfinex": col(rows, "bitfinex_udcusd_close"),
         "Coinbase": usdt / col(rows, "coinbase_usdtusdc_close")}
k = 1 + 0.05 * 3 / 365
loss = {n: (1 - p * k) * 100 for n, p in venue.items()}
usdt_disc = (1 - usdt) * 100
A, B, C = 1678503600, 1678658400, 1678712400
phase = {"before": t < A, "1": (t >= A) & (t < B), "2": (t > B) & (t < C),
         "3": (t >= C) & (t < C + 12 * 3600)}
P = np.array(list(venue.values()))
spread = (P.max(0) - P.min(0)) * 100
means = {n: {"hours": int(m.sum()), "USDT": usdt_disc[m].mean(),
             "spread": spread[m].mean(),
             **{v: loss[v][m].mean() for v in venue}}
         for n, m in phase.items()}
rng = np.random.default_rng(1)


def block_means(x, size=6, n=5000):
    size = min(size, len(x))
    s = rng.integers(0, len(x) - size + 1, (n, int(np.ceil(len(x) / size))))
    return np.array([np.concatenate([x[j:j + size] for j in r])[:len(x)].mean()
                     for r in s])


did = {}
for v in venue:
    net = loss[v] - usdt_disc
    for a, b in (("1", "2"), ("2", "3")):
        q = block_means(net[phase[a]]) - block_means(net[phase[b]])
        did[f"{v} {a}->{b}"] = {
            "before-after": means[a][v] - means[b][v],
            "with control": net[phase[a]].mean() - net[phase[b]].mean(),
            "ci": list(np.percentile(q, [2.5, 97.5]))}
i = list(t).index(B)
gap = abs(venue["Bitstamp"] - venue["Bitfinex"]) * 100
bound = [100 * par[n] / par["usdc_reserves_2023"]
         for n in ("svb_deposit_2023", "non_bny_deposit_2023")]
low = venue["Bitstamp"].min()
out["implied_loss"] = {
    "bounds": bound,
    "trough in 100M USD": {
        v: loss[v].max() / 100 * par["usdc_reserves_2023"] for v in venue},
    "annual return implied by buying at the trough":
        (1 / low - 1) * 365 / 3 * 100,
    "implied probability of losing the SVB deposit":
        loss["Bitstamp"][list(t).index(B) - 1] / bound[0],
    # trading costs of Table 5 included: slippage 5 bp, fee 1 bp, G/N
    "trough with trading costs": {
        v: (1 - venue[v].min() * 1.0006 * k - 100 / 1e7) * 100
        for v in venue},
    "hours above bounds with trading costs": {
        v: [int((100 * (1 - p * 1.0006 * k - 1e-5) > y).sum())
            for y in bound] for v, p in venue.items()},
    "trough at r=20%, d=7": (1 - low * (1 + .20 * 7 / 365)) * 100,
    "phases": means, "difference": did,
    "trough": {v: loss[v].max() for v in venue},
    "hours above bound 1": {v: int((loss[v] > bound[0]).sum()) for v in venue},
    "hours above bound 2": {v: int((loss[v] > bound[1]).sum()) for v in venue},
    "statement hour": {v: [loss[v][i - 1], loss[v][i]] for v in venue},
    "gap Bitstamp-Bitfinex": [gap[phase["before"]].mean(),
                              gap[phase["1"]].mean(), gap[phase["1"]].max()],
    "USDT max": usdt.max()}

# --- 6. redemption capacity (Section 7) --------------------------------
S, c = par["usde_supply"], par["coverage_dec24"]
cash, rlusd = par["cash"], par["cash_rlusd"]


def capacity(l, c, h):
    return np.minimum(1, l + (c - 1) * (1 - h) / h)


out["capacity h=10%"] = {
    "2026-12-23": capacity(par["cash_share_dec23"], par["coverage_dec23"], .1),
    "2026-12-24": capacity(cash / S, c, .1),
    "2026-12-25": capacity(cash / S, par["coverage_dec25"], .1),
    "2026-04-18": capacity(par["cash_april"] / par["supply_april"],
                           par["coverage_april"], .1)}
out["capacity h=1%"] = capacity(cash / S, c, .01)
out["raising W at h=10%, percentage points"] = {
    "1% of supply moved from lending to cash":
        100 * (capacity(cash / S + .01, c, .1) - capacity(cash / S, c, .1)),
    "1% of supply added to the reserve fund":
        100 * (capacity(cash / S, c + .01, .1) - capacity(cash / S, c, .1))}
rows = table("lending_pools.csv")
X = col(rows, "ethena_deposit_musd") / 100
pool = col(rows, "pool_deposits_musd") / 100
F = col(rows, "free_liquidity_musd") / 100
borrowed = pool - F
rl = np.array([r["asset"] == "RLUSD" for r in rows])
dep_total = par["lending_total"]


def withdraw(capture, repay):
    return np.minimum(X, capture * (F + repay * borrowed))


kappa = par["capture_share"]
scen = {"static": withdraw(1, 0), "crowded day 0": withdraw(kappa, 0),
        "5 days, median": withdraw(kappa, par["repay_5d_median"]),
        "5 days, p10": withdraw(kappa, par["repay_5d_p10"]),
        "pro rata": X / pool * F}
out["lending"] = {
    "covered deposits": X.sum(), "coverage": X.sum() / dep_total,
    **{n: [v.sum(), v.sum() / X.sum(), v[~rl].sum()] for n, v in scen.items()},
    "per pool static": {
        " ".join((r["venue"], r["chain"], r["asset"])): v
        for r, v in zip(rows, scen["static"])}}
need = {k: roll[k]["max"] / 100 * S for k in (1, 3, 7, 30)}
ladder = {}
for label, base, ok in (("all", cash, rl | True),
                        ("without RLUSD", cash - rlusd, ~rl)):
    L = {n: v[ok].sum() for n, v in scen.items()}
    rowsL = {"1 day, cash": (base, need[1]), "3 days, cash": (base, need[3]),
             "7 days, cash": (base, need[7]), "30 days, cash": (base, need[30]),
             "3 days, static": (base + L["static"], need[3]),
             "3 days, crowded": (base + L["crowded day 0"], need[3]),
             "7 days, median": (base + L["5 days, median"], need[7]),
             "7 days, p10": (base + L["5 days, p10"], need[7])}
    ladder[label] = {n: {"have": a, "need": b, "cover": a / b,
                         "gap": max(0, b - a),
                         "tolerable haircut": (c - 1) * S / (b - a + (c - 1) * S)
                         if b > a else None} for n, (a, b) in rowsL.items()}
out["ladder"] = ladder
out["weekly liquid share"] = {n: (cash + scen[n].sum()) / S
                              for n in ("5 days, median", "5 days, p10")}

# --- 6b. dashboard shares recomputed from the listed amounts (Section 2) ---
snap = table("dashboard_2026-12-25.csv")
amount = {}
for r in snap:
    amount.setdefault(r["block"], {})[r["item"]] = float(r["value_musd"])
stable = amount["Liquid Stables"]
total = sum(amount["Backing"].values()) + sum(stable.values())
out["dashboard 2026-12-25"] = {
    "stablecoins": sum(stable.values()),
    "stablecoins, share of listed total": sum(stable.values()) / total,
    "RLUSD, share of listed total": stable["RLUSD"] / total,
    "displayed shares, sum": sum(
        float(r["displayed_share_percent"] or 0) for r in snap),
    "available for redemption": sum(amount["Redemption Available"].values())}

# --- 7. circular lending ------------------------------------------------
U = par["loop_collateral"]
lam = par["loop_borrowed"] / U
two = [r["chain"] in ("Ink", "Avalanche") for r in rows]
gap7 = need[7] - cash
strict = par["loop_borrowed_strict"]
out["loop"] = {
    "Ethena share of deposits in the two pools": X[two].sum() / pool[two].sum(),
    # share of returned loans that Ethena can withdraw -> theta that closes
    # the 7-day gap, for all loans and for loans surely backed by USDe
    "theta by capture share": {
        f"{q:.3f}": {"all": gap7 / (q * lam * need[7]),
                     "strict": gap7 / (q * strict / U * need[7]),
                     "most recoverable, strict": q * strict}
        for q in (1, par["capture_share_sole_supplier"], kappa)},
    "7-day gap": gap7,
    "theta that closes the 7-day gap": (need[7] - cash) / (lam * need[7]),
    "with 6.6 lent against USDe":
        (need[7] - cash) / (par["loop_borrowed_strict"] / U * need[7]),
    "April collateral exit / supply fall": par["april_collateral_exit"]
    / (par["april_supply_start"] - par["april_supply_end"]),
    "loss threshold": c - lam,
    "loss amplification": S / (S - U)}


def plain(o):
    if isinstance(o, dict):
        return {str(k): plain(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)):
        return [plain(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return round(float(o), 4)
    return int(o) if isinstance(o, np.integer) else o


text = json.dumps(plain(out), indent=1, ensure_ascii=False)
(DATA / "results.json").write_text(text)
print(text)
