# Rags2Riches

每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。

> 僅供研究與紙上交易，不構成投資建議。

## 基金績效（更新至 2026-11-23，成立 2026-10-16）

| 基金 | 淨值 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | Beta | 勝率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $97,179 | -2.8% | +2.5% | -3.7% | -3.73 | 0.23 | 34.5% |
| 純量化基金 | $89,345 | -10.7% | -5.3% | -14.1% | -2.47 | 1.06 | 44.4% |
| SPY | — | -5.4% | — | — | — | 1.00 | — |

![淨值與回撤](reports/dashboard/nav.png)

## 目前持倉

**AI 基金**：SPY 19%

**純量化基金**：EXPD 11%、CRL 10%、MRNA 10%、TGT 10%、APA 10%、OKTA 10%、KDP 10%、RVTY 9%、VLO 9%、MPC 9%

## 連結

- [最新每日報告](reports/2026-11-23/summary.md)
- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)
- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)
- [設定與機密](docs/SETUP.md)
