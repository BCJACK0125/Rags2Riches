# Rags2Riches

每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。

> 僅供研究與紙上交易，不構成投資建議。

## 基金績效（更新至 2026-12-23，成立 2026-10-16）

| 基金 | 淨值 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | Beta | 勝率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $96,784 | -3.2% | +0.6% | -3.7% | -3.07 | 0.19 | 35.7% |
| 純量化基金 | $89,993 | -10.0% | -6.2% | -14.1% | -1.47 | 0.99 | 42.9% |
| SPY | — | -3.8% | — | — | — | 1.00 | — |

![淨值與回撤](reports/dashboard/nav.png)

## 目前持倉

**AI 基金**：SPY 5%

**純量化基金**：MRNA 11%、CRL 11%、MPC 11%、VTRS 10%、MAR 10%、TGT 10%、SN 10%、SWK 9%、MSI 9%、HAS 9%

## 連結

- [最新每日報告](reports/2026-12-23/summary.md)
- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)
- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)
- [設定與機密](docs/SETUP.md)
