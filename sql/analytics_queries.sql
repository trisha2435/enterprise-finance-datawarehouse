-- ============================================================
--  Enterprise Finance Data Warehouse — SQL Queries
-- ============================================================

-- ── 1. Monthly P&L Summary ───────────────────────────────────
SELECT
    year, month, entity, account_type,
    ROUND(actual, 2)                       AS actual_usd,
    ROUND(budget, 2)                       AS budget_usd,
    ROUND(variance, 2)                     AS variance_usd,
    ROUND(variance_pct, 2)                 AS variance_pct,
    status,
    txn_count
FROM fact_pnl
ORDER BY year, month, entity, account_type;


-- ── 2. Budget vs Actual by Entity ────────────────────────────
SELECT
    entity,
    account_type,
    ROUND(SUM(actual), 2)                  AS total_actual,
    ROUND(SUM(budget), 2)                  AS total_budget,
    ROUND(SUM(variance), 2)                AS total_variance,
    ROUND(SUM(variance) / NULLIF(SUM(budget),0) * 100, 2) AS overall_variance_pct,
    SUM(CASE WHEN status='Favorable' THEN 1 ELSE 0 END)  AS favorable_months,
    SUM(CASE WHEN status='Unfavorable' THEN 1 ELSE 0 END) AS unfavorable_months
FROM fact_pnl
GROUP BY entity, account_type
ORDER BY entity, total_actual DESC;


-- ── 3. Cost Center Spend vs Budget ───────────────────────────
SELECT
    cost_center,
    account_type,
    ROUND(SUM(actual), 2)                  AS total_actual,
    ROUND(SUM(budget), 2)                  AS total_budget,
    ROUND((SUM(actual) - SUM(budget)) / NULLIF(SUM(budget),0) * 100, 2) AS variance_pct,
    CASE
        WHEN (SUM(actual) - SUM(budget)) / NULLIF(SUM(budget),0) * 100 > 10 THEN 'Over Budget'
        WHEN (SUM(actual) - SUM(budget)) / NULLIF(SUM(budget),0) * 100 < -10 THEN 'Under Budget'
        ELSE 'On Track'
    END AS budget_status
FROM fact_cc_spend
GROUP BY cost_center, account_type
ORDER BY total_actual DESC;


-- ── 4. GL Account Drill-Down ─────────────────────────────────
SELECT
    account_type,
    gl_account,
    COUNT(*)                               AS transactions,
    ROUND(SUM(amount_usd), 2)             AS total_usd,
    ROUND(AVG(amount_usd), 2)             AS avg_usd,
    ROUND(SUM(amount_usd) * 100.0 /
          SUM(SUM(amount_usd)) OVER (PARTITION BY account_type), 2) AS pct_of_account_type
FROM financial_transactions
GROUP BY account_type, gl_account
ORDER BY account_type, total_usd DESC;


-- ── 5. Unreconciled Transaction Report ───────────────────────
SELECT
    account_type,
    gl_account,
    entity,
    COUNT(*)                               AS unreconciled_count,
    ROUND(SUM(amount_usd), 2)             AS unreconciled_amount,
    ROUND(AVG(amount_usd), 2)             AS avg_amount,
    MIN(date)                              AS earliest_unreconciled,
    MAX(date)                              AS latest_unreconciled
FROM financial_transactions
WHERE is_reconciled = 0
GROUP BY account_type, gl_account, entity
ORDER BY unreconciled_amount DESC;


-- ── 6. FX Exposure by Currency ────────────────────────────────
SELECT
    currency,
    COUNT(*)                               AS transactions,
    ROUND(SUM(amount_orig), 2)            AS total_original,
    ROUND(SUM(amount_usd), 2)             AS total_usd_equivalent,
    ROUND(SUM(amount_usd) * 100.0 /
          (SELECT SUM(amount_usd) FROM financial_transactions), 2) AS pct_of_total_usd,
    ROUND(AVG(amount_usd / NULLIF(amount_orig,0)), 4) AS effective_fx_rate
FROM financial_transactions
GROUP BY currency
ORDER BY total_usd_equivalent DESC;


-- ── 7. YoY Revenue Growth ────────────────────────────────────
WITH yearly AS (
    SELECT year, entity,
           SUM(amount_usd) AS revenue
    FROM financial_transactions
    WHERE account_type = 'Revenue'
    GROUP BY year, entity
)
SELECT
    curr.year, curr.entity,
    ROUND(curr.revenue, 2)                 AS revenue,
    ROUND(prev.revenue, 2)                 AS prior_year_revenue,
    ROUND((curr.revenue - prev.revenue) * 100.0 / NULLIF(prev.revenue,0), 2) AS yoy_growth_pct
FROM yearly curr
LEFT JOIN yearly prev ON curr.entity = prev.entity AND curr.year = prev.year + 1
ORDER BY curr.entity, curr.year;


-- ── 8. Quarterly Close Status ────────────────────────────────
SELECT
    year,
    quarter,
    COUNT(*)                               AS total_transactions,
    SUM(CASE WHEN is_reconciled THEN 1 ELSE 0 END) AS reconciled,
    SUM(CASE WHEN NOT is_reconciled THEN 1 ELSE 0 END) AS unreconciled,
    ROUND(SUM(CASE WHEN is_reconciled THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS reconciliation_pct,
    SUM(CASE WHEN period_closed THEN 1 ELSE 0 END) AS period_closed_count
FROM financial_transactions
GROUP BY year, quarter
ORDER BY year, quarter;


-- ── 9. Top Cost Centers by OpEx ──────────────────────────────
SELECT
    cost_center,
    ROUND(SUM(CASE WHEN account_type='OpEx' THEN amount_usd ELSE 0 END), 2)  AS opex_usd,
    ROUND(SUM(CASE WHEN account_type='CapEx' THEN amount_usd ELSE 0 END), 2) AS capex_usd,
    COUNT(*)                               AS total_transactions,
    ROUND(AVG(variance_pct), 2)            AS avg_budget_variance_pct
FROM financial_transactions
GROUP BY cost_center
ORDER BY opex_usd DESC;
