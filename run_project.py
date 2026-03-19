"""
Enterprise Finance Data Warehouse & Reporting System
Complete pipeline: generates star-schema financial data, runs ETL with
reconciliation checks, builds dimensional models, and outputs 5 dashboards.
Run: python run_project.py
"""

import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import warnings, os, logging
from datetime import datetime, timedelta
import random

warnings.filterwarnings("ignore")
logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
log = logging.getLogger(__name__)

BASE = os.path.dirname(__file__)
DATA = os.path.join(BASE, "data")
OUT  = os.path.join(BASE, "outputs")
VIZ  = os.path.join(BASE, "dashboards")
for d in [DATA, OUT, VIZ]: os.makedirs(d, exist_ok=True)

random.seed(33); np.random.seed(33)

PALETTE = ["#1B4F72","#2980B9","#E74C3C","#27AE60","#F39C12",
           "#8E44AD","#16A085","#D35400","#2C3E50","#7F8C8D"]

# ═══════════════════════════════════════════════════════
# DIMENSION TABLES (Star Schema)
# ═══════════════════════════════════════════════════════
COST_CENTERS = ["Engineering","Sales","Marketing","Finance","Operations","HR","Legal","Product","IT","Facilities"]
GL_ACCOUNTS  = {
    "Revenue":        ["Product Revenue","Service Revenue","License Revenue","Subscription Revenue","Other Revenue"],
    "COGS":           ["Direct Materials","Direct Labor","Manufacturing Overhead","Cloud Infrastructure","Support Costs"],
    "OpEx":           ["Salaries","Benefits","Marketing Spend","R&D","Travel","Software Licenses","Rent","Utilities"],
    "CapEx":          ["Equipment","Building Improvements","Software Development","Hardware","Vehicles"],
    "Liabilities":    ["Accounts Payable","Accrued Expenses","Deferred Revenue","Short-term Debt","Long-term Debt"],
}
ENTITIES     = ["Corporate HQ","North America","Europe","Asia Pacific","Latin America"]
CURRENCIES   = ["USD","EUR","GBP","CAD","JPY"]
FX_RATES     = {"USD":1.0,"EUR":1.09,"GBP":1.27,"CAD":0.74,"JPY":0.0067}

START = datetime(2021, 1, 1)
END   = datetime(2025, 12, 31)


def random_date(start, end):
    return start + timedelta(seconds=random.randint(0, int((end - start).total_seconds())))


# ═══════════════════════════════════════════════════════
# 1. GENERATE DATA
# ═══════════════════════════════════════════════════════
def generate_data():
    log.info("Generating financial transactions (fact table)...")
    N = 70_000
    records = []
    for i in range(N):
        date         = random_date(START, END)
        account_type = random.choice(list(GL_ACCOUNTS.keys()))
        account      = random.choice(GL_ACCOUNTS[account_type])
        cost_center  = random.choice(COST_CENTERS)
        entity       = random.choice(ENTITIES)
        currency     = random.choice(CURRENCIES)

        amt_base = {
            "Revenue":     np.random.lognormal(10, 1.2),
            "COGS":        np.random.lognormal(9, 1.1),
            "OpEx":        np.random.lognormal(8.5, 1.0),
            "CapEx":       np.random.lognormal(9.5, 1.3),
            "Liabilities": np.random.lognormal(10, 1.5),
        }[account_type]

        amount_orig   = round(amt_base, 2)
        amount_usd    = round(amount_orig * FX_RATES[currency], 2)
        budget_amt    = round(amount_usd * random.uniform(0.80, 1.25), 2)
        variance      = round(amount_usd - budget_amt, 2)
        variance_pct  = round(variance / budget_amt * 100, 2) if budget_amt != 0 else 0

        records.append({
            "txn_id":        f"TXN-{i+1:08d}",
            "date":          date.strftime("%Y-%m-%d"),
            "year":          date.year, "month": date.month,
            "quarter":       f"Q{(date.month-1)//3+1}",
            "fiscal_year":   date.year if date.month >= 2 else date.year - 1,
            "account_type":  account_type,
            "gl_account":    account,
            "cost_center":   cost_center,
            "entity":        entity,
            "currency":      currency,
            "amount_orig":   amount_orig,
            "amount_usd":    amount_usd,
            "budget_usd":    budget_amt,
            "variance_usd":  variance,
            "variance_pct":  variance_pct,
            "is_reconciled": random.random() > 0.03,
            "approver":      f"MGR-{random.randint(1,20):03d}",
            "period_closed": date.month < datetime.now().month or date.year < datetime.now().year,
        })

    df = pd.DataFrame(records)
    df.to_csv(f"{DATA}/financial_transactions.csv", index=False)
    log.info(f"  ✅ {len(df):,} transactions generated")

    # Monthly budget table
    log.info("Generating budget table...")
    budget_records = []
    for yr in range(2021, 2026):
        for mo in range(1, 13):
            for entity in ENTITIES:
                for acc_type in GL_ACCOUNTS.keys():
                    budget_records.append({
                        "year": yr, "month": mo, "entity": entity,
                        "account_type": acc_type,
                        "budget_amount": round(np.random.lognormal(12, 0.8), 2),
                    })
    budget_df = pd.DataFrame(budget_records)
    budget_df.to_csv(f"{DATA}/budget_table.csv", index=False)
    log.info(f"  ✅ {len(budget_df):,} budget rows generated")
    return df, budget_df


# ═══════════════════════════════════════════════════════
# 2. ETL - STAR SCHEMA BUILD
# ═══════════════════════════════════════════════════════
def run_etl(df, budget_df):
    log.info("ETL ▸ Building star schema dimensional model...")

    df["date"] = pd.to_datetime(df["date"])

    # Dim: Date
    dim_date = pd.DataFrame({
        "date":        pd.date_range(START, END),
    })
    dim_date["year"]    = dim_date["date"].dt.year
    dim_date["month"]   = dim_date["date"].dt.month
    dim_date["quarter"] = dim_date["date"].dt.quarter.apply(lambda x: f"Q{x}")
    dim_date["month_name"] = dim_date["date"].dt.strftime("%B")
    dim_date["is_month_end"] = dim_date["date"].dt.is_month_end
    dim_date.to_csv(f"{OUT}/dim_date.csv", index=False)

    # Dim: Account
    dim_account = pd.DataFrame([
        {"account_type": at, "gl_account": acct}
        for at, accts in GL_ACCOUNTS.items() for acct in accts
    ])
    dim_account["account_id"] = range(1, len(dim_account)+1)
    dim_account.to_csv(f"{OUT}/dim_account.csv", index=False)

    # Dim: Cost Center
    dim_cc = pd.DataFrame({"cost_center": COST_CENTERS, "cc_id": range(1, len(COST_CENTERS)+1)})
    dim_cc.to_csv(f"{OUT}/dim_cost_center.csv", index=False)

    # Validation — reconciliation check
    unreconciled = (~df["is_reconciled"]).sum()
    log.info(f"  Unreconciled transactions: {unreconciled:,} ({unreconciled/len(df)*100:.1f}%)")

    # Fact: Monthly P&L
    pnl = df.groupby(["year","month","entity","account_type"]).agg(
        actual=("amount_usd","sum"),
        budget=("budget_usd","sum"),
        txn_count=("txn_id","count"),
    ).reset_index()
    pnl["variance"]     = (pnl["actual"] - pnl["budget"]).round(2)
    pnl["variance_pct"] = (pnl["variance"] / pnl["budget"] * 100).round(2)
    pnl["status"]       = pnl["variance_pct"].apply(
        lambda x: "Favorable" if x > 5 else "Unfavorable" if x < -5 else "On Budget"
    )
    pnl.to_csv(f"{OUT}/fact_pnl.csv", index=False)

    # Fact: Cost Center Spend
    cc_spend = df[df["account_type"].isin(["OpEx","CapEx"])].groupby(
        ["year","quarter","cost_center","account_type"]
    ).agg(actual=("amount_usd","sum"), budget=("budget_usd","sum")).reset_index()
    cc_spend.to_csv(f"{OUT}/fact_cc_spend.csv", index=False)

    log.info(f"  ✅ Star schema built: {len(pnl):,} P&L rows | {len(cc_spend):,} cost center rows")

    total_rev = df[df["account_type"]=="Revenue"]["amount_usd"].sum()
    total_cogs = df[df["account_type"]=="COGS"]["amount_usd"].sum()
    total_opex = df[df["account_type"]=="OpEx"]["amount_usd"].sum()
    gross_profit = total_rev - total_cogs
    ebitda = gross_profit - total_opex

    print(f"\n{'═'*55}\n  FINANCE DATA WAREHOUSE — SUMMARY\n{'═'*55}")
    print(f"  Total Transactions : {len(df):>12,}")
    print(f"  Total Revenue      : ${total_rev/1e9:>11.2f}B")
    print(f"  Gross Profit       : ${gross_profit/1e9:>11.2f}B")
    print(f"  EBITDA             : ${ebitda/1e9:>11.2f}B")
    print(f"  Gross Margin       : {gross_profit/total_rev*100:>11.1f}%")
    print(f"{'═'*55}\n")
    return df, pnl, cc_spend


# ═══════════════════════════════════════════════════════
# 3. DASHBOARDS
# ═══════════════════════════════════════════════════════
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,"grid.alpha":0.3})

def plot_pnl_dashboard(df, pnl):
    fig, axes = plt.subplots(2, 3, figsize=(20, 10))
    fig.suptitle("Enterprise P&L Dashboard", fontsize=16, fontweight="bold")

    rev = df[df["account_type"]=="Revenue"].groupby(df["date"].dt.to_period("M"))["amount_usd"].sum()
    rev.index = rev.index.to_timestamp()
    axes[0,0].fill_between(rev.index, rev.values/1e6, alpha=0.3, color=PALETTE[1])
    axes[0,0].plot(rev.index, rev.values/1e6, color=PALETTE[1], linewidth=2)
    axes[0,0].set_title("Monthly Revenue ($M)"); axes[0,0].tick_params(axis="x", rotation=30)

    acc_rev = df.groupby("account_type")["amount_usd"].sum().sort_values(ascending=False)
    axes[0,1].bar(acc_rev.index, acc_rev.values/1e9, color=PALETTE[:5], edgecolor="white", width=0.7)
    axes[0,1].set_title("Total by Account Type ($B)"); axes[0,1].tick_params(axis="x", rotation=30)

    entity_rev = df[df["account_type"]=="Revenue"].groupby("entity")["amount_usd"].sum()
    axes[0,2].pie(entity_rev.values, labels=entity_rev.index, autopct="%1.1f%%",
                  colors=PALETTE[:5], wedgeprops=dict(edgecolor="white",linewidth=2))
    axes[0,2].set_title("Revenue by Entity")

    status = pnl["status"].value_counts()
    colors_s = {"Favorable":"#2ECC71","On Budget":"#3498DB","Unfavorable":"#E74C3C"}
    axes[1,0].bar(status.index, status.values,
                  color=[colors_s.get(s,"gray") for s in status.index], edgecolor="white", width=0.5)
    axes[1,0].set_title("Budget Variance Status")

    yoy = df.groupby(["year","account_type"])["amount_usd"].sum().unstack(fill_value=0)
    yoy.plot(kind="bar", ax=axes[1,1], color=PALETTE[:5], edgecolor="none", width=0.7)
    axes[1,1].set_title("Spend by Account Type YoY")
    axes[1,1].set_xlabel("")
    axes[1,1].yaxis.set_major_formatter(mtick.FuncFormatter(lambda x,_: f"${x/1e9:.1f}B"))
    axes[1,1].legend(fontsize=8)
    axes[1,1].tick_params(axis="x", rotation=0)

    curr = df.groupby("currency")["amount_usd"].sum().sort_values(ascending=False)
    axes[1,2].bar(curr.index, curr.values/1e9, color=PALETTE[:5], edgecolor="white", width=0.6)
    axes[1,2].set_title("USD-Equivalent Spend by Currency ($B)")

    plt.tight_layout()
    path = os.path.join(VIZ, "01_pnl_dashboard.png")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close()
    print(f"  Saved: {path}")


def plot_budget_variance(pnl):
    fig, axes = plt.subplots(2, 2, figsize=(18, 10))
    fig.suptitle("Budget vs Actual Variance Analysis", fontsize=16, fontweight="bold")

    agg = pnl.groupby("account_type")[["actual","budget"]].sum()
    x = range(len(agg))
    axes[0,0].bar([i-0.2 for i in x], agg["budget"]/1e9, 0.4, label="Budget", color=PALETTE[9], edgecolor="white")
    axes[0,0].bar([i+0.2 for i in x], agg["actual"]/1e9, 0.4, label="Actual", color=PALETTE[0], edgecolor="white")
    axes[0,0].set_xticks(list(x)); axes[0,0].set_xticklabels(agg.index, rotation=30, ha="right")
    axes[0,0].set_title("Budget vs Actual by Account Type ($B)"); axes[0,0].legend()

    axes[0,1].hist(pnl["variance_pct"].clip(-50,50), bins=40, color=PALETTE[2], edgecolor="white", alpha=0.85)
    axes[0,1].axvline(0, color="black", linestyle="--", linewidth=2)
    axes[0,1].set_title("Variance % Distribution")
    axes[0,1].set_xlabel("Variance %")

    entity_var = pnl.groupby("entity")["variance"].mean().sort_values()
    colors_ev  = ["#E74C3C" if v < 0 else "#2ECC71" for v in entity_var.values]
    axes[1,0].barh(entity_var.index, entity_var.values/1e6, color=colors_ev, edgecolor="white")
    axes[1,0].axvline(0, color="black", linewidth=1)
    axes[1,0].set_title("Avg Variance by Entity ($M)")
    axes[1,0].set_xlabel("$M")

    mo_var = pnl.groupby(["year","month"])["variance_pct"].mean().reset_index()
    for yr, color in zip([2022,2023,2024,2025], PALETTE[:4]):
        sub = mo_var[mo_var["year"]==yr]
        axes[1,1].plot(sub["month"], sub["variance_pct"], marker="o", linewidth=2, label=str(yr), color=color)
    axes[1,1].axhline(0, color="black", linestyle="--", linewidth=1)
    axes[1,1].set_title("Monthly Variance % by Year"); axes[1,1].legend(fontsize=9)
    axes[1,1].set_xticks(range(1,13))

    plt.tight_layout()
    path = os.path.join(VIZ, "02_budget_variance.png")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close()
    print(f"  Saved: {path}")


def plot_cost_center(cc_spend):
    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    fig.suptitle("Cost Center Spend Analysis", fontsize=16, fontweight="bold")

    cc_total = cc_spend.groupby("cost_center")["actual"].sum().sort_values(ascending=False)
    axes[0].bar(cc_total.index, cc_total.values/1e9, color=PALETTE[:len(cc_total)], edgecolor="white", width=0.7)
    axes[0].set_title("Total OpEx+CapEx by Cost Center ($B)"); axes[0].tick_params(axis="x", rotation=40)

    cc_pivot = cc_spend.groupby(["cost_center","account_type"])["actual"].sum().unstack(fill_value=0)
    cc_pivot.div(cc_pivot.sum(axis=1), axis=0).plot(
        kind="bar", ax=axes[1], stacked=True,
        color=[PALETTE[0],PALETTE[3]], edgecolor="none"
    )
    axes[1].set_title("OpEx vs CapEx Mix by Cost Center"); axes[1].set_xlabel("")
    axes[1].tick_params(axis="x", rotation=40); axes[1].legend(title="Type")

    cc_var = cc_spend.groupby("cost_center")[["actual","budget"]].sum()
    cc_var["variance_pct"] = ((cc_var["actual"]-cc_var["budget"])/cc_var["budget"]*100)
    cc_var = cc_var.sort_values("variance_pct")
    axes[2].barh(cc_var.index, cc_var["variance_pct"],
                 color=["#E74C3C" if v > 0 else "#2ECC71" for v in cc_var["variance_pct"]],
                 edgecolor="white")
    axes[2].axvline(0, color="black", linewidth=1)
    axes[2].set_title("Budget Variance % by Cost Center (over = red)")

    plt.tight_layout()
    path = os.path.join(VIZ, "03_cost_center_analysis.png")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close()
    print(f"  Saved: {path}")


def plot_reconciliation(df):
    fig, axes = plt.subplots(1, 3, figsize=(20, 6))
    fig.suptitle("Data Quality & Reconciliation Report", fontsize=16, fontweight="bold")

    rec = df["is_reconciled"].value_counts()
    axes[0].pie([rec.get(True,0), rec.get(False,0)],
                labels=["Reconciled","Unreconciled"], autopct="%1.1f%%",
                colors=["#2ECC71","#E74C3C"], wedgeprops=dict(edgecolor="white",linewidth=2))
    axes[0].set_title("Reconciliation Status")

    unr_mo = df[~df["is_reconciled"]].groupby(df["date"].dt.to_period("M")).size()
    unr_mo.index = unr_mo.index.to_timestamp()
    axes[1].fill_between(unr_mo.index, unr_mo.values, alpha=0.3, color="#E74C3C")
    axes[1].plot(unr_mo.index, unr_mo.values, color="#E74C3C", linewidth=2)
    axes[1].set_title("Unreconciled Transactions per Month"); axes[1].tick_params(axis="x", rotation=30)

    unr_by_type = df[~df["is_reconciled"]].groupby("account_type").size()
    axes[2].bar(unr_by_type.index, unr_by_type.values, color=PALETTE[:5], edgecolor="white", width=0.6)
    axes[2].set_title("Unreconciled by Account Type"); axes[2].tick_params(axis="x", rotation=30)

    plt.tight_layout()
    path = os.path.join(VIZ, "04_reconciliation.png")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close()
    print(f"  Saved: {path}")


def plot_gl_drill(df):
    fig, axes = plt.subplots(2, 2, figsize=(18, 10))
    fig.suptitle("GL Account Drill-Down & FX Analysis", fontsize=16, fontweight="bold")

    rev_by_gl = df[df["account_type"]=="Revenue"].groupby("gl_account")["amount_usd"].sum().sort_values(ascending=False)
    axes[0,0].barh(rev_by_gl.index[::-1], rev_by_gl.values[::-1]/1e9, color=PALETTE[1], edgecolor="white")
    axes[0,0].set_title("Revenue by GL Account ($B)")

    opex_gl = df[df["account_type"]=="OpEx"].groupby("gl_account")["amount_usd"].sum().sort_values(ascending=False)
    axes[0,1].barh(opex_gl.index[::-1], opex_gl.values[::-1]/1e9, color=PALETTE[2], edgecolor="white")
    axes[0,1].set_title("OpEx by GL Account ($B)")

    fx = df.groupby("currency")["amount_orig"].sum()
    axes[1,0].pie(fx.values, labels=fx.index, autopct="%1.1f%%",
                  colors=PALETTE[:5], wedgeprops=dict(edgecolor="white",linewidth=2))
    axes[1,0].set_title("Transaction Volume by Original Currency")

    axes[1,1].hist(df["variance_pct"].clip(-100,100), bins=40, color=PALETTE[0], edgecolor="white", alpha=0.85)
    axes[1,1].axvline(0, color="black", linestyle="--", linewidth=2, label="On budget")
    axes[1,1].set_title("Budget Variance % Distribution (All Transactions)")
    axes[1,1].legend()

    plt.tight_layout()
    path = os.path.join(VIZ, "05_gl_drill_down.png")
    fig.savefig(path, dpi=150, bbox_inches="tight"); plt.close()
    print(f"  Saved: {path}")


if __name__ == "__main__":
    df, budget_df       = generate_data()
    df, pnl, cc_spend   = run_etl(df, budget_df)
    print("Generating dashboards...")
    plot_pnl_dashboard(df, pnl)
    plot_budget_variance(pnl)
    plot_cost_center(cc_spend)
    plot_reconciliation(df)
    plot_gl_drill(df)
    print(f"\n✅ All outputs saved to /outputs/ and /dashboards/")
