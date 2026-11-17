# Rags2Riches

每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。

> 僅供研究與紙上交易，不構成投資建議。

## 基金績效（更新至 2026-11-16，成立 2026-10-16）

| 基金 | 淨值 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | Beta | 勝率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $98,261 | -1.7% | +1.3% | -1.9% | -3.09 | 0.26 | 42.1% |
| 純量化基金 | $90,072 | -9.9% | -6.9% | -14.1% | -2.83 | 1.31 | 33.3% |
| SPY | — | -3.1% | — | — | — | 1.00 | — |

![淨值與回撤](reports/dashboard/nav.png)

## 目前持倉

**AI 基金**：SPY 26%、PSX 7%、VLO 4%、MPC 4%、CNC 3%

**純量化基金**：EXPD 11%、APA 11%、VLO 10%、OKTA 10%、AMD 10%、CRL 10%、MPC 10%、KDP 10%、RVTY 9%、ILMN 9%

## 連結

- [最新每日報告](reports/2026-11-16/summary.md)
- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)
- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)
- [設定與機密](docs/SETUP.md)
