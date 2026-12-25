# USDC 與 USDe 的錨定機制：資料與程式

DeFi Final Project，題目 E。作者：謝維佳（R15944016）。

本專案保存報告（`report.pdf`）所用的資料快照，可依此重現其中的主要計算結果與圖。

## 執行方式

以 Python 3.13 測試。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd code
python3 analysis.py   # 印出所有計算結果，並寫入 data/results.json
python3 figures.py    # 讀取 results.json，重畫 figures/ 內的九張圖
```

`analysis.py` 不需要網路連線。信賴區間與取整模擬使用固定的隨機種子，重複執行的結果相同。

`figures.py` 需要一套楷體字型。報告使用全字庫正楷體 TW-Kai，請自
[全字庫](https://www.cns11643.gov.tw/) 下載，將檔案 `TW-Kai-98_1.ttf`
放入 `fonts/` 資料夾；程式亦接受標楷體等已安裝的楷體。

## 檔案

```text
report.pdf               報告
requirements.txt         Python 套件版本
code/analysis.py         套利損益、迴歸、隱含損失率、流動性壓力測試
code/figures.py          圖 1 至圖 9
data/                    資料快照（見下表）
figures/                 figures.py 的輸出
```

## 資料

| 檔案 | 內容 | 期間（UTC） | 來源 |
| --- | --- | --- | --- |
| `usdc_2023_hourly.csv` | USDC 與 USDT 每小時價格，100 筆 | 2023-03-10 09:00 至 03-14 12:00 | Bitstamp、Bitfinex、Coinbase 公開 API |
| `usde_2025_hourly.csv` | USDe 每小時價格，30 筆 | 2025-10-10 14:00 至 10-11 19:00 | Binance、Curve 公開 API |
| `usde_2025_hourly_extended.csv` | USDe 其後的每小時價格，70 筆，用以比較同為 100 小時的觀察期間 | 2025-10-11 20:00 至 10-14 17:00 | Binance 公開 API |
| `usde_2026_daily_low.csv` | USDe 每日最低價，18 筆 | 2026-04-15 至 05-02 | Binance 公開 API |
| `usde_daily.csv` | USDe 每日供給（百萬枚）與價格，449 筆 | 2025-10-02 至 2026-12-24 | DefiLlama 公開 API |
| `lending_pools.csv` | Ethena 於九個借貸來源的存款與池中閒置資金 | 2026-12-24 至 12-25 | Ethena 儀表板、Aavescan、Blockscout、Morpho |
| `parameters.csv` | 儀表板讀數與引用的估計值，逐列附日期與來源 | 見 `as_of` 欄 | 見 `source` 欄 |
| `dashboard_2026-12-25.csv` | 儀表板的支持資產明細與可供贖回金額（百萬美元），用以核對占比 | 2026-12-25 02:00 | Ethena 儀表板 |
| `results.json` | `analysis.py` 的輸出 | — | 本專案計算 |

儀表板與借貸池為即時資料，數值會隨時間改變，因此以快照保存。

## 處理規則

- 供給以百萬枚為單位取整後計算日變動。449 筆每日資料得到 448 筆日變動；主要迴歸
  排除 2026-02-02 的異常報價，使用其中 447 筆。
- 分組不含下界、含上界，變動為零者歸入「無淨贖回」。
- 儀表板註明各項數值不會加總至 100%。支持資產的「穩定幣」含 USDtb 與 USDG，流動性
  分析則採用另一欄位「可供贖回的穩定幣」（RLUSD、USDT、USDC、PYUSD），兩者金額不同。
- 套利損益採用 `parameters.csv` 中六位小數的價格，未進一步四捨五入。
