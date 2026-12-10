# Sample Equity Research Reports

This directory stores completed Vietnamese equity research reports generated using the **VN Equity Analyst** Agent Skill (`skills/vn-equity-analyst/SKILL.md`) grounded with verified market data from `scripts/tech_analyzer.py`.

## Recommended Naming Convention

```text
sample_reports/
├── BMP_full_research_YYYY-MM-DD.md
├── DVP_full_research_YYYY-MM-DD.md
├── SSI_full_research_YYYY-MM-DD.md
└── README.md
```

## How to Add a New Report

1. **Generate verified technical facts & chart:**
   ```bash
   python scripts/tech_analyzer.py --ticker BMP --days 180
   ```
   This outputs `assets/BMP_summary.json` (grounded `FACT` metrics) and `assets/BMP_chart.png`.

2. **Run the VN Equity Analyst Skill (Mode 2 — 10-Layer Full Equity Research):**
   Provide the generated `assets/{TICKER}_summary.json` alongside verified consolidated financial statements (BCTC hợp nhất, 3–5 years) to your AI assistant loaded with `skills/vn-equity-analyst/SKILL.md`.

3. **Save the audited 16-section report here** following the structure:
   - Executive Summary & Epistemic Scope (`FACT` / `ASSUMPTION` / `ESTIMATE` / `OPINION` / `FORECAST`)
   - Layers 1–10 (Macro → Industry → Business → Financials & Earnings Quality → Sector KPIs → OHLCV Technicals → Cash Flow/Sentiment → Multi-Scenario Valuation → Catalysts, Risks & Devil's Advocate → 100-Point Weighted Score)
   - Missing Data Disclosure & Thesis Invalidation Triggers
   - Primary References

## Planned Showcase Reports

| Ticker | Exchange | Sector | Focus Areas | Status |
| :--- | :---: | :--- | :--- | :---: |
| **BMP** | HOSE | Construction Materials (Plastics) | High ROE/ROIC, cash conversion (CFO/NPATMI), dividend yield | Planned |
| **DVP** | HOSE | Seaport & Logistics | Port throughput KPIs, cash balance, defensive valuation | Planned |
| **SSI** | HOSE | Securities & Brokerage | Market liquidity cycle, margin lending, proprietary book, P/B valuation | Planned |
