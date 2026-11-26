# Rags2Riches

每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。

> 僅供研究與紙上交易，不構成投資建議。

## 基金績效（更新至 2026-11-25，成立 2026-10-16）

| 基金 | 淨值 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | Beta | 勝率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $97,030 | -3.0% | +3.1% | -3.7% | -3.79 | 0.23 | 33.3% |
| 純量化基金 | $89,606 | -10.4% | -4.3% | -14.1% | -2.30 | 1.05 | 44.4% |
| SPY | — | -6.1% | — | — | — | 1.00 | — |

![淨值與回撤](reports/dashboard/nav.png)

## 目前持倉

**AI 基金**：SPY 15%

**純量化基金**：EXPD 11%、MRNA 11%、TGT 10%、APA 10%、CRL 10%、OKTA 10%、KDP 10%、RVTY 9%、VLO 9%、MPC 9%

## 連結

- [最新每日報告](reports/2026-11-25/summary.md)
- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)
- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)
- [設定與機密](docs/SETUP.md)
