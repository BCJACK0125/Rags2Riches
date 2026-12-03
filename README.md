# Rags2Riches

每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。

> 僅供研究與紙上交易，不構成投資建議。

## 基金績效（更新至 2026-12-03，成立 2026-10-16）

| 基金 | 淨值 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | Beta | 勝率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $97,402 | -2.6% | +0.6% | -3.7% | -3.00 | 0.23 | 34.4% |
| 純量化基金 | $95,837 | -4.2% | -1.0% | -14.1% | -0.67 | 1.05 | 38.5% |
| SPY | — | -3.2% | — | — | — | 1.00 | — |

![淨值與回撤](reports/dashboard/nav.png)

## 目前持倉

**AI 基金**：SPY 14%、LLY 3%、MPC 2%、VLO 2%、PSX 2%

**純量化基金**：CRWD 11%、OKTA 10%、CRL 10%、TGT 10%、BBY 10%、MRNA 10%、APA 10%、VTRS 9%、VLO 9%、MPC 9%

## 連結

- [最新每日報告](reports/2026-12-03/summary.md)
- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)
- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)
- [設定與機密](docs/SETUP.md)
