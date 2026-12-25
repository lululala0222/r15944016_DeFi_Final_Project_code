"""Draw the figures. Run after analysis.py: python3 figures.py"""
import csv
import datetime as dt
import json
from pathlib import Path

import matplotlib
matplotlib.use("pdf")
import matplotlib.dates as md
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager as fm
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
RESULT = json.loads((ROOT / "data" / "results.json").read_text())


# register regular-script fonts that matplotlib's cache may not list yet
for path in fm.findSystemFonts() + [str(p) for p in ROOT.glob("fonts/*.ttf")]:
    if "kai" in Path(path).name.lower():
        fm.fontManager.addfont(path)


def first_installed(*wanted):
    names = {f.name for f in fm.fontManager.ttflist}
    for n in wanted:
        if n in names:
            return n
    raise SystemExit("Install one of these fonts: " + ", ".join(wanted))


# TW-Kai is the font of the paper; the others are regular-script substitutes
CJK = first_installed("TW-Kai", "TW\\-Kai", "BiauKaiTC", "BiauKai", "DFKai-SB",
                      "Kaiti TC")
# TrueType only: matplotlib embeds OpenType/CFF fonts such as TeX Gyre Termes
# with a wrong type, and some PDF readers then drop the text
LATIN = first_installed("Times New Roman", "Liberation Serif", "STIXGeneral")
BLUE, ORANGE, GREEN = "#257de0", "#f07020", "#0a9d7c"
GREY, DARK = "#9a9a9a", "#333333"
plt.rcParams.update({
    "font.family": [LATIN, CJK], "font.size": 8, "pdf.fonttype": 42,
    "mathtext.fontset": "stix", "axes.linewidth": .6, "axes.edgecolor": "#777",
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.labelsize": 8, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "xtick.major.width": .6, "ytick.major.width": .6, "xtick.major.size": 2.5,
    "ytick.major.size": 2.5, "grid.color": "#dddddd", "grid.linewidth": .5,
    "legend.frameon": False, "legend.fontsize": 7.5,
    "axes.unicode_minus": False})
ONE, TWO = 3.45, 7.1
UTC = dt.timezone.utc


def table(name):
    with open(ROOT / "data" / name) as f:
        return list(csv.DictReader(f))


def col(rows, key):
    return np.array([float(r[key]) for r in rows])


def when(t):
    return [dt.datetime.fromtimestamp(x, UTC) for x in t]


def save(fig, name):
    (ROOT / "figures").mkdir(exist_ok=True)
    fig.savefig(ROOT / "figures" / f"{name}.pdf")
    plt.close(fig)


def box(ax, x, y, w, h, text, fc, ec, size=8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, fc=fc, ec=ec, lw=.8,
                                boxstyle="round,pad=0,rounding_size=1.2"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=size, linespacing=1.35)


def arrow(ax, p, q, color="#555", rad=0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=8,
                                 color=color, lw=1, shrinkA=0, shrinkB=0,
                                 connectionstyle=f"arc3,rad={rad}"))


# --- mechanism -----------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(TWO, 2.05))
for ax, (coin, issuer, settle, who, fc, ec) in zip(axes, (
        ("USDC", "發行人 Circle", "美元經銀行匯款交割",
         "Circle Mint 客戶", "#e6f0fc", BLUE),
        ("USDe", "發行人 Ethena", "穩定幣於鏈上交割",
         "白名單造市商（Mint User）", "#fdeadf", ORANGE))):
    ax.axis("off")
    ax.set(xlim=(0, 100), ylim=(0, 100))
    ax.text(50, 97, coin, ha="center", va="center", fontsize=9.5)
    box(ax, 15, 72, 70, 18, f"初級市場：{issuer}\n{settle}", fc, ec)
    box(ax, 15, 40, 70, 13, who, "#f4f4f4", "#999")
    box(ax, 15, 9, 70, 13, "次級市場：交易所與 DEX", "#f4f4f4", "#999")
    for a, b in ((22, 40), (53, 72)):
        arrow(ax, (34, a), (34, b), ec)
        arrow(ax, (66, b), (66, a), "#7a7a7a")
    for x, y, s, ha in ((31, 31, "買進", "right"), (31, 62.5, "贖回", "right"),
                        (69, 62.5, "鑄造", "left"), (69, 31, "賣出", "left")):
        ax.text(x, y, s, ha=ha, va="center")
    ax.text(34, 3, "市價低於 1", ha="center", va="center", color=DARK)
    ax.text(66, 3, "市價高於 1", ha="center", va="center", color=DARK)
fig.subplots_adjust(left=0, right=1, top=1, bottom=0, wspace=.02)
save(fig, "mechanism")

# --- three stress events -------------------------------------------------
a = table("usdc_2023_hourly.csv")
b = table("usde_2025_hourly.csv")
c = table("usde_2026_daily_low.csv")
fig, ax = plt.subplots(1, 3, figsize=(TWO, 2.25), sharey=True,
                       gridspec_kw={"width_ratios": [1.35, 1.05, 1],
                                    "wspace": .06})
for i, (rows, key, color) in enumerate(((a, "bitstamp_usdcusd", BLUE),
                                        (b, "binance_usdeusdt", ORANGE))):
    x = when(col(rows, "timestamp") + 3600)
    low, close = (100 * (col(rows, f"{key}_{k}") - 1)
                  for k in ("low", "close"))
    ax[i].vlines(x, low, close, color=color, alpha=.35, lw=1)
    ax[i].plot(x, close, color=color, lw=1.2)
ax[1].plot(x, 100 * (col(b, "curve_usdeusdc_low") - 1), color=GREEN, lw=1.1)
ax[1].text(x[-1], -2, "Curve 最低價", color=GREEN, ha="right", va="top",
           fontsize=7.5)
x3 = [dt.datetime.fromisoformat(r["date"]) for r in c]
ax[2].plot(x3, 100 * (col(c, "binance_usdeusdt_low") - 1), color=ORANGE,
           lw=1.2)
for p, s in zip(ax, ("(a) USDC，2023 年 3 月（Bitstamp）",
                     "(b) USDe，2025 年 10 月（Binance）",
                     "(c) USDe，2026 年 4 月（每日最低）")):
    p.set_title(s, fontsize=8, loc="left", pad=4)
    p.axhline(0, color="#999", lw=.5, zorder=1)
    p.grid(axis="y")
    p.set_ylim(-37, 3)
ax[0].xaxis.set_major_locator(md.DayLocator())
ax[0].xaxis.set_major_formatter(md.DateFormatter("%-m/%-d"))
ax[1].xaxis.set_major_locator(md.HourLocator(byhour=[0, 12]))
ax[1].xaxis.set_major_formatter(plt.FuncFormatter(
    lambda v, _: "10/11" if md.num2date(v).hour == 0 else "12 時"))
ax[2].xaxis.set_major_locator(md.DayLocator(bymonthday=[18, 25]))
ax[2].xaxis.set_major_formatter(md.DateFormatter("%-m/%-d"))
ax[0].set_ylabel("市價偏離 1 的幅度（%）")
line = {"arrowstyle": "-", "color": "#888", "lw": .6}
at = dt.datetime
ax[0].annotate("最低收盤 0.863\n最低成交 0.805",
               (at(2023, 3, 11, 8, tzinfo=UTC), -13.9),
               (at(2023, 3, 11, 17, tzinfo=UTC), -25), fontsize=7.5,
               arrowprops=line)
ax[1].annotate("最低成交 0.65\n該小時收 0.937",
               (at(2025, 10, 10, 22, tzinfo=UTC), -34.5),
               (at(2025, 10, 11, 2, tzinfo=UTC), -29), fontsize=7.5,
               arrowprops=line)
ax[2].text(at(2026, 4, 15), -5.2, "六日淨贖回 19.7 億美元", fontsize=7.5,
           va="center")
zoom = ax[2].inset_axes([.17, .1, .79, .56])  # same data, in basis points
zoom.axvspan(at(2026, 4, 19), at(2026, 4, 24), color="#f1f1f1", lw=0)
low = 1e4 * (col(c, "binance_usdeusdt_low") - 1)
zoom.plot(x3, low, color=ORANGE, lw=1.2, marker="o", ms=2)
zoom.set(ylim=(-14, 1), yticks=[0, -5, -10])
zoom.set_title("局部放大（bp）", fontsize=7.2, loc="left", pad=3)
i = int(low.argmin())
zoom.annotate("最低 0.9988", (x3[i], low[i]), (at(2026, 4, 24), -12.6),
              fontsize=7, va="center", arrowprops=line)
zoom.xaxis.set_major_locator(md.DayLocator(bymonthday=[18, 25]))
zoom.xaxis.set_major_formatter(md.DateFormatter("%-m/%-d"))
zoom.tick_params(labelsize=6.8)
zoom.grid(axis="y")
fig.subplots_adjust(left=.065, right=.995, top=.91, bottom=.09)
save(fig, "events")

# --- net redemption against discount (447 of 448 daily changes) ----------
rows = table("usde_daily.csv")
supply, price = col(rows, "supply_million"), col(rows, "price_usd")
red = -(supply[1:] / supply[:-1] - 1) * 100
disc = (1 - price[1:]) * 1e4
keep = np.array([r["date"] != "2026-02-02" for r in rows[1:]])
fig, ax = plt.subplots(figsize=(ONE, 1.92))
be = {k: v["break_even_bp"] for k, v in RESULT["arbitrage"].items()}
fit = RESULT["regression"]["without outlier"]
ax.axhspan(0, be["USDe to USDT"], color="#f1f1f1", lw=0)
ax.axhline(be["USDe to USDC"], color="#888", lw=.7, ls=(0, (4, 3)))
ax.scatter(red[keep], disc[keep], s=7, color=ORANGE, alpha=.45, lw=0)
g = np.array([-6, 11.5])
ax.plot(g, fit["const"] + fit["slope"] * g, color=DARK, lw=1)
ax.text(11.4, 10.6, "兌換 USDC 的兩平折價 8.8 bp", ha="right", fontsize=7.2)
ax.text(11.4, 32.8, "兌換 USDT 的兩平折價 33.9 bp", ha="right", va="top",
        fontsize=7.2)
ax.set(xlim=(-6, 11.8), ylim=(-50, 45), xlabel="單日淨贖回占供給的比例（%）",
       ylabel="當日結束時的折價（bp）")
ax.grid(axis="y")
fig.subplots_adjust(left=.135, right=.985, top=.98, bottom=.165)
save(fig, "regression")

# --- implied loss --------------------------------------------------------
t = col(a, "timestamp")
usdt = col(a, "bitstamp_usdtusd_close")
venue = {"Coinbase": usdt / col(a, "coinbase_usdtusdc_close"),
         "Bitfinex": col(a, "bitfinex_udcusd_close"),
         "Bitstamp": col(a, "bitstamp_usdcusd_close")}
x = when(t + 3600)
start, stmt, bank = when([1678503600, 1678659300, 1678712400])
fig, ax = plt.subplots(2, 1, figsize=(ONE, 3.1), sharex=True,
                       gridspec_kw={"height_ratios": [3, 1], "hspace": .12})
for p in ax:
    p.axvspan(start, stmt, color="#f4f4f4", lw=0)
    p.axvspan(stmt, bank, color="#e4e8ee", lw=0)
    p.grid(axis="y")
k = 1 + .05 * 3 / 365
for (n, p), color in zip(venue.items(), (ORANGE, GREEN, BLUE)):
    ax[0].plot(x, (1 - p * k) * 100, color=color, lw=1.1, label=n)
for y, s in zip(RESULT["implied_loss"]["bounds"],
                ("上界一 7.8%", "上界二 10.2%")):
    ax[0].axhline(y, color="#666", lw=.7, ls=(0, (4, 3)))
    ax[0].text(x[-1], y + .15, s, ha="right", va="bottom", fontsize=7.5)
for z, s in ((start, "階段一"), (stmt, "階段二"), (bank, "階段三")):
    ax[0].text(z + dt.timedelta(hours=.8), 15.7, s, va="top", fontsize=7.5)
ax[0].set(ylim=(-1, 16), yticks=range(0, 17, 4), ylabel="隱含損失率 E（%）")
ax[0].legend(loc="lower left", bbox_to_anchor=(-.02, 1), ncol=3,
             handlelength=1.3, borderaxespad=.1, columnspacing=1.2)
ax[1].plot(x, (usdt - 1) * 100, color=DARK, lw=1)
ax[1].set(ylim=(-.1, 1.7), ylabel="USDT 溢價（%）", xlabel="UTC 日期")
ax[1].xaxis.set_major_locator(md.DayLocator())
ax[1].xaxis.set_major_formatter(md.DateFormatter("%-m/%-d"))
ax[1].yaxis.label.set_size(7)
fig.align_ylabels(ax)
fig.subplots_adjust(left=.13, right=.985, top=.935, bottom=.1)
save(fig, "implied_loss")

# --- supply --------------------------------------------------------------
fig, ax = plt.subplots(figsize=(ONE, 1.7))
x = [dt.datetime.fromisoformat(r["date"]) for r in rows]
ax.fill_between(x, supply / 100, color=ORANGE, alpha=.13, lw=0)
ax.plot(x, supply / 100, color=ORANGE, lw=1.2)
ax.set(ylim=(0, 160), ylabel="USDe 供給（億枚）", xlim=(x[0], x[-1]))
ax.grid(axis="y")
ax.xaxis.set_major_locator(md.MonthLocator(bymonth=[10, 1, 4, 7]))
ax.xaxis.set_major_formatter(md.DateFormatter("%Y/%-m"))
ax.annotate("2025/10/11–12\n單日減少 11.1%", (at(2025, 10, 12), 131),
            (at(2025, 11, 25), 122), fontsize=7.5, va="center",
            arrowprops=line)
ax.annotate("2026/4/19–26\n七日減少 34.4%", (at(2026, 4, 23), 42),
            (at(2026, 5, 15), 84), fontsize=7.5, va="center", arrowprops=line)
fig.subplots_adjust(left=.125, right=.965, top=.97, bottom=.115)
save(fig, "supply")

# --- capacity ------------------------------------------------------------
h = np.linspace(1, 25, 400)
fig, ax = plt.subplots(figsize=(ONE, 1.92))
par = {r["name"]: float(r["value"]) for r in table("parameters.csv")}
for cash, c0, color in (
        (par["cash_april"] / par["supply_april"], par["coverage_april"], GREY),
        (par["cash"] / par["usde_supply"], par["coverage_dec24"], ORANGE)):
    w = np.minimum(1, cash + (c0 - 1) * (100 - h) / h)
    ax.plot(h, 100 * w, color=color, lw=1.4)
for k, s in (("7", "七日最大淨贖回"), ("3", "三日"), ("1", "單日")):
    y = RESULT["rolling"][k]["max"]
    ax.axhline(y, color="#666", lw=.7, ls=(0, (4, 3)))
    ax.text(1.4, y - 7.5, f"{s} {y:.1f}%", fontsize=7.5)
ax.text(8, 70, "2026 年 4 月事件前（現金 52.6%）", fontsize=7.5, color="#555")
ax.text(5.6, 47, "2026/12/24（現金 24.5%）", fontsize=7.5)
ax.set(xlim=(1, 25), ylim=(0, 102), xlabel="出售資產的加權平均折價 h（%）",
       ylabel="最大可承受贖回比例 W（%）", xticks=[1, 5, 10, 15, 20, 25])
ax.grid(axis="y")
fig.subplots_adjust(left=.125, right=.985, top=.98, bottom=.165)
save(fig, "capacity")

# --- lending pools -------------------------------------------------------
rows = table("lending_pools.csv")
label = {"Ink": "Aave Ink", "Avalanche": "Aave Avalanche", "Plasma":
         "Aave Plasma", "X Layer": "Aave X Layer", "Base": "Morpho Base"}
name = [label.get(r["chain"], ("Aave " if "Aave" in r["venue"] else "Morpho ")
                  + r["asset"]) for r in rows]
X = col(rows, "ethena_deposit_musd") / 100
F = col(rows, "free_liquidity_musd") / 100
o = np.argsort(X)
name, X, W = [name[i] for i in o], X[o], np.minimum(X, F)[o]
fig, ax = plt.subplots(figsize=(ONE, 2.2))
y = np.arange(len(X))
ax.barh(y, W, color=GREEN, height=.62, label="當下可提領上限")
ax.barh(y, X - W, left=W, color="#d6d6d6", height=.62, label="已被借出")
for i in y:
    ax.text(X[i] + .08, i, f"{W[i]:.2f} / {X[i]:.2f}（{W[i] / X[i]:.0%}）",
            va="center", fontsize=7.3)
ax.set(yticks=y, yticklabels=name, xlim=(0, 8.3), xticks=[0, 2, 4, 6],
       xlabel="Ethena 存款（億美元）")
ax.spines["left"].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend(loc="lower right", handlelength=1.1, bbox_to_anchor=(1.01, .02))
fig.subplots_adjust(left=.255, right=.985, top=.99, bottom=.15)
save(fig, "pools")

# --- liquidity against redemptions ----------------------------------------
fig, ax = plt.subplots(figsize=(ONE, 2.05))
cash = par["cash"]
bars = [(p, s, RESULT["ladder"]["all"][k]["have"] - cash,
         RESULT["ladder"]["all"][k]["need"], note) for p, s, k, note in (
    (0, "單日", "1 day, cash", ""), (1.25, "三日", "3 days, crowded", "即時提領"),
    (2.5, "七日", "7 days, median", "還款中位數"),
    (3.5, "七日", "7 days, p10", "還款第 10\n百分位"))]
for p, s, lend, need, note in bars:
    ax.bar(p, cash, .62, color=GREEN)
    ax.bar(p, lend, .62, bottom=cash, color="#9ad8c8")
    ax.plot([p - .42, p + .42], [need, need], color=DARK, lw=1.6)
    ax.text(p, max(cash + lend, need) + .5,
            f"{(cash + lend) / need:.2f} 倍", ha="center", fontsize=7.5)
ax.set(xticks=[b[0] for b in bars], ylim=(0, 26), ylabel="億美元",
       xticklabels=[b[1] + ("\n" + b[4] if b[4] else "") for b in bars])
ax.tick_params(axis="x", length=0)
ax.grid(axis="y")
ax.set_axisbelow(True)
handles = [plt.Rectangle((0, 0), 1, 1, color=GREEN),
           plt.Rectangle((0, 0), 1, 1, color="#9ad8c8"),
           plt.Line2D([], [], color=DARK, lw=1.6)]
ax.legend(handles, ["可供贖回的穩定幣", "借貸部位可收回", "情境所需金額"],
          loc="upper left", ncol=3, handlelength=1.1, columnspacing=.9,
          fontsize=7.2, bbox_to_anchor=(-.02, 1.02))
fig.subplots_adjust(left=.105, right=.985, top=.98, bottom=.2)
save(fig, "ladder")

# --- circular lending ----------------------------------------------------
fig, ax = plt.subplots(figsize=(ONE, 1.4))
ax.axis("off")
ax.set(xlim=(0, 100), ylim=(0, 41))
box(ax, .5, 11, 24, 15, "Ethena\n（支持資產）", "#fdeadf", ORANGE, 7.5)
box(ax, 38, 11, 24, 15, "Aave 借貸池\nInk、Avalanche", "#e3f6f1", GREEN, 7.5)
box(ax, 75.5, 11, 24, 15, "循環借貸者\n（持有 USDe）", "#e6f0fc", BLUE, 7.5)
arrow(ax, (24.5, 21), (38, 21))
arrow(ax, (62, 21), (75.5, 21))
arrow(ax, (75.5, 14.5), (62, 14.5))
arrow(ax, (87, 26), (13, 26), rad=.2)
for px, py, s in ((31.2, 27.6, "存入\n8.25 億"), (68.8, 27.6, "借出\n7.86 億"),
                  (68.8, 7, "抵押 USDe\n8.70 億"), (50, 38.5,
                                               "以借得資金再取得 USDe")):
    ax.text(px, py, s, ha="center", va="center", fontsize=7.2, color=DARK,
            linespacing=1.2)
fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
save(fig, "loop")
