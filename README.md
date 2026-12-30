# Rags2Riches

每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。

> 僅供研究與紙上交易，不構成投資建議。

## 基金績效（更新至 2026-12-29，成立 2026-10-16）

| 基金 | 淨值 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | Beta | 勝率 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $97,016 | -3.0% | +0.6% | -3.7% | -2.74 | 0.19 | 37.0% |
| 純量化基金 | $91,033 | -9.0% | -5.4% | -14.1% | -1.24 | 0.98 | 40.9% |
| SPY | — | -3.5% | — | — | — | 1.00 | — |

![淨值與回撤](reports/dashboard/nav.png)

## 目前持倉

**AI 基金**：SPY 17%、QQQ 7%、HUM 4%、CRWD 2%、OKTA 1%、CPAY 1%、MRNA 1%、MSI 1%、PANW 1%、CAH 0%

**純量化基金**：MPC 11%、CRL 11%、MRNA 10%、OKTA 10%、HAS 10%、VTRS 10%、TGT 10%、SN 9%、MSI 9%、SWK 9%

## 連結

- [最新每日報告](reports/2026-12-29/summary.md)
- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)
- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)
- [設定與機密](docs/SETUP.md)
