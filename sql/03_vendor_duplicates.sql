-- =============================================================================
-- 03_vendor_duplicates.sql
-- Larkspur Supply Co. — Vendor & Duplicate Payment Detection
-- =============================================================================
-- Purpose:  Identify three AP control exceptions:
--             (a) Exact duplicate payments
--             (b) Near-duplicate vendor names (same vendor, different spellings)
--             (c) Potential split invoices (same vendor, amounts sum to round
--                 number within a 7-day window)
--
-- Control objective mapping (SOX AP):
--   (a) Recalculation of duplicate payment testing
--   (b) Review of vendor master for duplicate/ghost vendors
--   (c) Testing of payment authorisation threshold compliance
--
-- Note: Vendor name normalisation was done in clean_transactions.py.
--       This model uses vendor_id as the canonical join key; near-duplicate
--       detection uses the stg_vendors.duplicate_of column set at source.
--
-- Output tables:
--   ap_dup_exact          — exact duplicate transactions
--   ap_dup_vendor         — payments to near-duplicate vendor IDs
--   ap_split_invoices     — suspected split-invoice pairs
--   ap_exception_summary  — one-row summary for dashboard
-- =============================================================================

-- (a) Exact duplicate transactions
-- Definition: same vendor_id + invoice_number + amount, appearing more than once
DROP TABLE IF EXISTS ap_dup_exact;
CREATE TABLE ap_dup_exact AS
SELECT
    a.transaction_id,
    a.date,
    a.vendor_id,
    a.vendor_name,
    a.invoice_number,
    a.amount,
    a.account_code,
    'duplicate_transaction'     AS exception_type,
    b.transaction_id            AS matched_transaction_id,
    'Same vendor_id + invoice_number + amount' AS rule_description
FROM stg_ap_transactions a
JOIN stg_ap_transactions b
    ON  a.vendor_id       = b.vendor_id
    AND a.invoice_number  = b.invoice_number
    AND a.amount          = b.amount
    AND a.transaction_id  > b.transaction_id   -- avoid self-join duplicates
WHERE a.vendor_id != '';

-- (b) Payments to near-duplicate vendor IDs
-- (canonical vendor has duplicate_of = '' ; variants have duplicate_of = canonical_id)
DROP TABLE IF EXISTS ap_dup_vendor;
CREATE TABLE ap_dup_vendor AS
SELECT
    t.transaction_id,
    t.date,
    t.vendor_id,
    t.vendor_name,
    t.invoice_number,
    t.amount,
    v.duplicate_of              AS canonical_vendor_id,
    cv.vendor_name              AS canonical_vendor_name,
    'near_duplicate_vendor'     AS exception_type,
    'Vendor ID maps to a known near-duplicate of ' || v.duplicate_of AS rule_description
FROM stg_ap_transactions t
JOIN stg_vendors v
    ON  t.vendor_id   = v.vendor_id
    AND v.duplicate_of != ''
LEFT JOIN stg_vendors cv
    ON  cv.vendor_id  = v.duplicate_of;

-- (c) Suspected split invoices
-- Definition: same vendor_id, two transactions within 7 days,
--             amounts sum to a round number (divisible by 100)
DROP TABLE IF EXISTS ap_split_invoices;
CREATE TABLE ap_split_invoices AS
SELECT
    a.transaction_id            AS tx_id_1,
    b.transaction_id            AS tx_id_2,
    a.vendor_id,
    a.vendor_name,
    a.date                      AS date_1,
    b.date                      AS date_2,
    a.amount                    AS amount_1,
    b.amount                    AS amount_2,
    ROUND(a.amount + b.amount, 2) AS combined_amount,
    'split_invoice'             AS exception_type,
    'Same vendor, amounts sum to round number within 7-day window' AS rule_description
FROM stg_ap_transactions a
JOIN stg_ap_transactions b
    ON  a.vendor_id       = b.vendor_id
    AND a.transaction_id  < b.transaction_id
    AND a.date            IS NOT NULL
    AND b.date            IS NOT NULL
    AND ABS(julianday(a.date) - julianday(b.date)) <= 7
    AND ROUND(a.amount + b.amount, 0) % 100 = 0
    AND (a.amount + b.amount) >= 500    -- minimum threshold
WHERE a.vendor_id != '';

-- Exception summary
DROP TABLE IF EXISTS ap_exception_summary;
CREATE TABLE ap_exception_summary AS
SELECT
    'Exact Duplicate Transactions'   AS exception_type,
    COUNT(*)                         AS exception_count,
    ROUND(SUM(amount), 2)            AS amount_at_risk
FROM ap_dup_exact
UNION ALL
SELECT
    'Near-Duplicate Vendor Names',
    COUNT(*),
    ROUND(SUM(amount), 2)
FROM ap_dup_vendor
UNION ALL
SELECT
    'Suspected Split Invoices',
    COUNT(*),
    ROUND(SUM(amount_1 + amount_2), 2)
FROM ap_split_invoices;
