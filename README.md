# VN Equity AI Analyst

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Agent Skill](https://img.shields.io/badge/Agent_Skill-VN_Equity_Analyst-0F172A?logo=openai&logoColor=white)](skills/vn-equity-analyst/SKILL.md)
[![Applied AI](https://img.shields.io/badge/Applied_AI-Epistemic_Guardrails-22C55E)](#epistemic-guardrails--anti-hallucination)
[![Finance](https://img.shields.io/badge/Market-HOSE_%7C_HNX_%7C_UPCoM-F59E0B)](#system-architecture)

> **Grounded, institutional-style Vietnamese equity research powered by a 10-layer domain Agent Skill and verified Python market data.**

---

## Problem & Motivation

General-purpose LLMs frequently fail at financial analysis—especially in emerging markets like Vietnam (`HOSE`, `HNX`, `UPCoM`)—for three reasons:
1. **Numerical Hallucination:** Models fabricate stock prices, OHLCV series, RSI/EMA values, or financial statement figures when data is not grounded.
2. **Unstructured Reasoning:** Ad-hoc prompts produce surface-level summaries that conflate consolidated vs. standalone financials, ignore cash-flow quality (`CFO` vs. `NPATMI`), and miss sector-specific KPIs (e.g., real estate legal milestones or port throughput).
3. **Confirmation Bias:** Without explicit counter-arguments and invalidation criteria, AI commentary tends to agree with the user's thesis.

**VN Equity AI Analyst** solves this by decoupling **quantitative data grounding** (a deterministic Python CLI that pulls real market data and computes technical indicators into verified `FACT` JSON) from **structured domain reasoning** (a reusable Agent Skill enforcing 6 analysis modes, a 10-layer research pipeline, strict epistemic tagging, Devil's Advocate scrutiny, and a 100-point weighted scoring matrix).

---

## System Architecture

```mermaid
flowchart LR
    A["Real Market Data\n(Python / vnstock + yfinance fallback)"] --> B["Verified JSON Facts\n(assets/{TICKER}_summary.json\n& OHLCV Technical Chart)"]
    B --> C["VN Equity Analyst Agent Skill\n(6 Modes / 10 Layers /\nEpistemic Guardrails)"]
    C --> D["Audited 16-Section Report\n& 100-Point Weighted Score\n(with Devil's Advocate)"]
```

---

## Key Capabilities

### 1. Reusable Agent Skill (`skills/vn-equity-analyst/SKILL.md`)
- **6 Analysis Modes:**
  1. **Strategic Stock Screening** — 10 fundamental/technical/liquidity criteria grouped into Tiers A, B, and C.
  2. **10-Layer Full Equity Research** — End-to-end 16-section institutional report covering Macro, Industry, Business Model, 3–5Y Financials, Sector-Specific KPIs, OHLCV Technicals, Cash Flow/Sentiment, Valuation, Catalysts/Risks, and Scoring.
  3. **Financial Statement & Earnings Quality Audit** — 3–5 years of consolidated financials (`BCTC hợp nhất`), direct `NPATMI` vs. `CFO` reconciliation, working capital & receivables checks, and 6-column variance tables.
  4. **OHLCV Technical & Price Action Analysis** — 7-part framework (Price Action, Market Structure, Indicators, Volume/MA20, Multi-Timeframe, 3 Actionable Scenarios with invalidation triggers, Conclusion).
  5. **Intrinsic Valuation** — Forward P/E, EV/EBITDA, DCF, SOTP, and project-level RNAV/NAV (for real estate) with Bear/Base/Bull cases and Sensitivity Matrix.
  6. **Daily Market Monitoring & Risk Management** — Session updates, foreign/proprietary flows, and disciplined capital allocation rules.

### 2. Epistemic Guardrails & Anti-Hallucination
- **Mandatory 5-Tag Separation:** Every claim distinguishes between `FACT`, `ASSUMPTION`, `ESTIMATE`, `OPINION`, and `FORECAST`.
- **Zero Fabricated Figures:** Missing figures must be disclosed in a dedicated **"Missing Data"** section rather than guessed.
- **Devil's Advocate & Thesis Invalidation:** Requires at least 5 structured counter-arguments plus explicit **Thesis Invalidation Triggers**.

### 3. 100-Point Weighted Scoring Matrix

| Dimension | Default Weight |
| :--- | :---: |
| Financials & Earnings Quality | **20** |
| Business Quality | **15** |
| Industry Outlook | **15** |
| Valuation | **15** |
| Technicals (Price & Volume) | **15** |
| Cash Flow & Market Sentiment | **10** |
| Governance & Risk | **10** |
| **Total** | **100** |

---

## Sample Output

Running the technical analyzer on **FPT** (`python scripts/tech_analyzer.py --ticker FPT --days 180`) produces both a dark/navy technical chart and a machine-readable `FACT` JSON summary (`assets/FPT_summary.json`):

![FPT 180-Day Technical Chart](assets/FPT_chart.png)

---

## Repository Structure

```text
vn-equity-ai-analyst/
├── skills/
│   └── vn-equity-analyst/
│       └── SKILL.md            # Reusable Agent Skill specification (6 modes, 10 layers)
├── scripts/
│   └── tech_analyzer.py        # CLI tool: vnstock/yfinance OHLCV -> FACT JSON + dark chart
├── assets/
│   ├── FPT_chart.png           # Generated sample technical chart
│   └── FPT_summary.json        # Generated verified FACT summary JSON
├── sample_reports/
│   └── README.md               # Guide for adding audited 16-section stock reports (BMP, DVP, SSI)
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Generate Verified Technical Facts & Chart
```bash
python scripts/tech_analyzer.py --ticker FPT --days 180
```

Optional flags:
```bash
python scripts/tech_analyzer.py --ticker BMP --days 180 --source auto --output-dir assets
```

This generates:
- `assets/FPT_summary.json` — Verified latest OHLCV, `EMA20`, `EMA50`, `RSI(14)`, `MACD`, and `Volume/MA20` ratio tagged as `FACT`.
- `assets/FPT_chart.png` — 3-panel technical chart (Price + EMAs, Volume + MA20, RSI14).

### 3. Run the Equity Research Agent Skill
Load `skills/vn-equity-analyst/SKILL.md` into your AI agent workspace (Antigravity, Claude Code, Cursor, etc.), attach `assets/{TICKER}_summary.json` and the company's consolidated financial statements, and request any of the 6 analysis modes (e.g., *"Run Mode 2 Full Equity Research on FPT using `assets/FPT_summary.json`"*).

---

## Disclaimer

This repository is an **educational and applied AI research project** built to demonstrate grounded financial reasoning and agentic skill design. Nothing in this repository—nor any report generated using it—constitutes investment advice, a solicitation, or a recommendation to buy or sell any security. Always verify primary disclosures from HOSE, HNX, VSDC, and audited corporate financial statements before making financial decisions.
