-- =============================================================================
-- 01_staging.sql
-- Larkspur Supply Co. — Staging Layer
-- =============================================================================
-- Purpose:  Load CSV source files into typed SQLite tables with constraints.
--           This is the boundary where we enforce schema: every downstream
--           model assumes this layer is clean and typed.
--
-- Run after: generate_larkspur.py, clean_transactions.py
-- =============================================================================

-- Products reference table
CREATE TABLE IF NOT EXISTS stg_products (
    product_id      TEXT PRIMARY KEY,
    product_name    TEXT NOT NULL,
    category        TEXT NOT NULL,
    standard_cost   REAL NOT NULL CHECK (standard_cost > 0),
    list_price      REAL NOT NULL CHECK (list_price > 0)
);

-- Vendor master
CREATE TABLE IF NOT EXISTS stg_vendors (
    vendor_id       TEXT PRIMARY KEY,
    vendor_name     TEXT NOT NULL,
    category        TEXT NOT NULL,
    duplicate_of    TEXT,           -- NULL for canonical vendors
    active          TEXT NOT NULL DEFAULT 'Y'
);

-- Clean AP transactions (post-cleaning-script)
CREATE TABLE IF NOT EXISTS stg_ap_transactions (
    transaction_id  TEXT PRIMARY KEY,
    date            TEXT,           -- ISO 8601 or NULL if unparseable
    vendor_id       TEXT,
    vendor_name     TEXT NOT NULL,
    account_code    TEXT NOT NULL,
    invoice_number  TEXT NOT NULL,
    amount          REAL NOT NULL CHECK (amount > 0),
    notes           TEXT
);

-- Subscription contracts
CREATE TABLE IF NOT EXISTS stg_contracts (
    contract_id     TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL,
    product_id      TEXT NOT NULL,
    start_date      TEXT NOT NULL,
    end_date        TEXT NOT NULL,
    contract_type   TEXT NOT NULL CHECK (contract_type IN ('monthly','annual')),
    monthly_value   REAL NOT NULL,
    total_value     REAL NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('active','cancelled'))
);

-- Contract modification events
CREATE TABLE IF NOT EXISTS stg_contract_events (
    event_id        TEXT PRIMARY KEY,
    contract_id     TEXT NOT NULL,
    event_date      TEXT NOT NULL,
    event_type      TEXT NOT NULL CHECK (event_type IN ('upgrade','downgrade','refund','cancellation')),
    delta_amount    REAL NOT NULL DEFAULT 0,
    notes           TEXT
);

-- Sales transactions (cleaned inline — anomalies kept, flagged in model 04)
CREATE TABLE IF NOT EXISTS stg_sales (
    transaction_id  TEXT PRIMARY KEY,
    date            TEXT NOT NULL,
    channel         TEXT NOT NULL CHECK (channel IN ('DTC','Wholesale')),
    customer_id     TEXT NOT NULL,
    product_id      TEXT NOT NULL REFERENCES stg_products(product_id),
    quantity        INTEGER NOT NULL,
    unit_price      REAL NOT NULL,
    amount          REAL NOT NULL,
    hour            INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23)
);
