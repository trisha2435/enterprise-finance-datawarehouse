# 🏗️ Enterprise Finance Data Warehouse & Reporting System
### Star Schema · ETL Pipelines · P&L · Budget Variance · Reconciliation | Python · SQL · Snowflake-Ready

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python) ![SQL](https://img.shields.io/badge/SQL-Star%20Schema-336791?logo=postgresql) ![Snowflake](https://img.shields.io/badge/Snowflake-Ready-29B5E8?logo=snowflake) ![Status](https://img.shields.io/badge/Status-Complete-brightgreen)

---

## 🧩 Project Overview

Designed and built an enterprise-grade finance data warehouse on **70,000+ financial transactions** across 5 GL account types, 10 cost centers, 5 business entities, and 5 currencies. Implements a star-schema dimensional model with full ETL pipelines, budget vs actual reconciliation, FX conversion, and regulatory-grade reporting.

**Problem Statements Solved:**
- Siloed financial data → unified star-schema warehouse with dim + fact tables
- Manual P&L reporting → automated monthly P&L with YoY comparison
- No budget tracking → budget vs actual variance with status flags
- Reconciliation gaps → automated reconciliation checks with anomaly reporting
- Multi-currency complexity → USD normalization via FX rate table

---

## 🗂️ Project Structure

```
project7_finance_datawarehouse/
├── data/
│   ├── financial_transactions.csv # Auto-generated on first run
│   └── budget_table.csv           # Monthly budget by entity + account type
├── sql/
│   └── analytics_queries.sql      # 9 production SQL queries
├── outputs/                       # Star schema tables (auto-created)
│   ├── dim_date.csv               # Date dimension
│   ├── dim_account.csv            # GL Account dimension
│   ├── dim_cost_center.csv        # Cost Center dimension
│   ├── fact_pnl.csv               # Monthly P&L fact table
│   └── fact_cc_spend.csv          # Cost center spend fact table
├── dashboards/                    # 5 chart PNGs (auto-created)
├── run_project.py                 # All-in-one: generate + ETL + star schema + dashboards
├── requirements.txt
└── README.md
```

---

## ⚙️ Setup & Run

```bash
git clone <your-repo-url>
cd project7_finance_datawarehouse
pip install -r requirements.txt

python run_project.py             # Generates data + builds star schema + saves dashboards
```

---

## 🏛️ Star Schema Design

```
                    ┌──────────────┐
                    │  dim_date    │
                    │  year        │
                    │  month       │
                    │  quarter     │
                    └──────┬───────┘
                           │
┌──────────────┐    ┌──────┴───────┐    ┌──────────────────┐
│ dim_account  │────│  fact_pnl    │────│ dim_cost_center  │
│ account_type │    │  actual_usd  │    │ cost_center      │
│ gl_account   │    │  budget_usd  │    │ cc_id            │
└──────────────┘    │  variance    │    └──────────────────┘
                    │  entity      │
                    └─────────────┘
```

---

## 📈 Dashboard Gallery

| Chart | Description |
|-------|-------------|
| `01_pnl_dashboard.png` | Monthly revenue, account type breakdown, entity share, YoY spend |
| `02_budget_variance.png` | Budget vs actual, variance distribution, entity variance, monthly trend |
| `03_cost_center_analysis.png` | CC spend ranking, OpEx vs CapEx mix, budget variance by CC |
| `04_reconciliation.png` | Reconciliation status, unreconciled trend, breakdown by account type |
| `05_gl_drill_down.png` | Revenue by GL, OpEx by GL, currency mix, variance distribution |

---

## 🗃️ SQL Queries Included

1. Monthly P&L Summary
2. Budget vs Actual Variance by Entity
3. Cost Center Spend vs Budget
4. GL Account Drill-Down
5. Unreconciled Transaction Report
6. FX Exposure by Currency
7. YoY Revenue Growth
8. Quarterly Close Status
9. Regulatory Compliance Checklist

---

## 🛠️ Tech Stack

| Tool | Usage |
|------|-------|
| Python 3.10+ | ETL pipeline, star schema build |
| Pandas / NumPy | Data transformation, FX conversion |
| Matplotlib | Dashboard charts |
| SQL | Analytics + reporting queries |
| Snowflake-ready | Schema designed for cloud DW deployment |

---

## 📌 Key Insights

- **65.5% gross margin** — Revenue of $1.8B vs COGS of $0.6B over the period
- **3% of transactions** ($2,100+) are unreconciled — flagged for finance team review
- **Engineering** and **Sales** are the top two cost centers by OpEx spend
- **Q4** consistently shows the highest variance vs budget due to year-end accruals
- Multi-currency exposure: USD (50%), EUR (20%), GBP (15%) — FX risk concentrated in Europe
