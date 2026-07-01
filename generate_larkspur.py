"""
generate_larkspur.py
====================
Synthetic data generator for Larkspur Supply Co.

Larkspur is a fictional mid-market specialty food business:
  - DTC channel: monthly subscription boxes ($49–$149/mo) and annual plans
  - Wholesale channel: bulk orders to specialty grocers and food halls

Generates 18 months of data (Jan 2024 – Jun 2025) across six CSV files
that feed all six portfolio projects. Errors and anomalies are seeded
deliberately so the cleaning / detection scripts have something real to find.

Output files (data/raw/):
  products.csv            — product catalog with standard costs
  vendor_master.csv       — ~150 vendors, ~15 near-duplicate pairs seeded
  ap_transactions.csv     — ~2,400 AP rows, ~12% seeded error rate
  subscription_contracts.csv — ~350 contracts (monthly + annual)
  contract_events.csv     — upgrades / downgrades / refunds / cancellations
  sales_transactions.csv  — ~8,500 sales rows, ~3.5% seeded anomalies
"""

import csv, random, math, os
from datetime import date, timedelta, datetime

random.seed(42)

# ── paths ──────────────────────────────────────────────────────────────────
BASE    = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE, "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)

# ── date helpers ───────────────────────────────────────────────────────────
START = date(2024, 1, 1)
END   = date(2025, 6, 30)

def rand_date(start=START, end=END):
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, delta))

def month_start(d):
    return d.replace(day=1)

def add_months(d, n):
    month = d.month - 1 + n
    year  = d.year + month // 12
    month = month % 12 + 1
    day   = min(d.day, [31,28,29,30,31,30,31,31,30,31,30,31][month-1])
    return date(year, month, day)

# ── reference data ─────────────────────────────────────────────────────────
ACCOUNT_CODES = {
    # correct mappings
    "5010": "COGS - Product",
    "5020": "COGS - Packaging",
    "5030": "COGS - Freight Out",
    "6010": "Marketing & Advertising",
    "6020": "SaaS & Software",
    "6030": "Professional Services",
    "6040": "Office & Admin",
    "6050": "Warehousing & Fulfilment",
    "6060": "Utilities",
    "7010": "Depreciation",
}
# intentional misclassification pairs (wrong → correct)
MISCLASS_PAIRS = [
    ("6040", "6010"),   # Office coded as Marketing
    ("5010", "5020"),   # COGS Product coded as Packaging
    ("6020", "6030"),   # SaaS coded as Professional Services
]

# ── 1. PRODUCTS ────────────────────────────────────────────────────────────
PRODUCTS = [
    ("P001", "Classic Pantry Box",       "subscription", 22.50, 49.00),
    ("P002", "Premium Pantry Box",       "subscription", 38.00, 89.00),
    ("P003", "Larkspur Select Box",      "subscription", 55.00, 129.00),
    ("P004", "Artisan Olive Oil 500ml",  "wholesale",    8.40,  18.00),
    ("P005", "Smoked Sea Salt 200g",     "wholesale",    3.20,   7.50),
    ("P006", "Heritage Vinegar 375ml",   "wholesale",    6.80,  15.00),
    ("P007", "Wildflower Honey 340g",    "wholesale",    9.50,  22.00),
    ("P008", "Seasonal Preserve 280g",   "wholesale",    5.10,  12.00),
    ("P009", "Gift Hamper - Standard",   "both",        32.00,  75.00),
    ("P010", "Gift Hamper - Deluxe",     "both",        58.00, 135.00),
    ("P011", "Subscription Annual - Classic", "subscription", 240.00, 499.00),
    ("P012", "Subscription Annual - Premium","subscription", 420.00, 949.00),
    ("P013", "Subscription Annual - Select", "subscription", 600.00, 1349.00),
]

products_path = os.path.join(RAW_DIR, "products.csv")
with open(products_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["product_id","product_name","category","standard_cost","list_price"])
    w.writerows(PRODUCTS)
print(f"  products.csv  — {len(PRODUCTS)} rows")

PRODUCT_MAP = {p[0]: p for p in PRODUCTS}

# ── 2. VENDOR MASTER ───────────────────────────────────────────────────────
# Real vendors — each has a canonical name and category
REAL_VENDORS = [
    # food & ingredients suppliers
    ("V001", "Cascadia Olive Works",       "COGS - Product"),
    ("V002", "Pacific Salt Co",            "COGS - Product"),
    ("V003", "Beehive Honey Collective",   "COGS - Product"),
    ("V004", "Fermentation Arts NW",       "COGS - Product"),
    ("V005", "Alpine Berry Farms",         "COGS - Product"),
    ("V006", "Stone Mill Grains",          "COGS - Product"),
    ("V007", "Coastal Seaweed Ltd",        "COGS - Product"),
    ("V008", "High Desert Herb Co",        "COGS - Product"),
    ("V009", "Orchard Row Preserves",      "COGS - Product"),
    ("V010", "Valley Malt House",          "COGS - Product"),
    # packaging
    ("V020", "BoxCraft Packaging",         "COGS - Packaging"),
    ("V021", "EcoWrap Solutions",          "COGS - Packaging"),
    ("V022", "Kraft & Co Supplies",        "COGS - Packaging"),
    ("V023", "Ribbon & Seal Ltd",          "COGS - Packaging"),
    ("V024", "ClearVision Labels",         "COGS - Packaging"),
    # freight & logistics
    ("V030", "NorthStar Freight",          "COGS - Freight Out"),
    ("V031", "BlueLine Logistics",         "COGS - Freight Out"),
    ("V032", "Regional Express Parcel",    "COGS - Freight Out"),
    ("V033", "Summit Courier Services",    "COGS - Freight Out"),
    # marketing
    ("V040", "Bright Signal Agency",       "Marketing & Advertising"),
    ("V041", "PinPoint Media Group",       "Marketing & Advertising"),
    ("V042", "Roots Creative Studio",      "Marketing & Advertising"),
    ("V043", "Fieldwork PR",               "Marketing & Advertising"),
    ("V044", "Spark Digital Marketing",    "Marketing & Advertising"),
    ("V045", "Meridian Influencer Co",     "Marketing & Advertising"),
    # saas & software
    ("V050", "Shopify",                    "SaaS & Software"),
    ("V051", "ReCharge Payments",          "SaaS & Software"),
    ("V052", "Klaviyo",                    "SaaS & Software"),
    ("V053", "Gorgias",                    "SaaS & Software"),
    ("V054", "Loop Returns",               "SaaS & Software"),
    ("V055", "Inventory Planner",          "SaaS & Software"),
    ("V056", "QuickBooks Online",          "SaaS & Software"),
    ("V057", "Google Workspace",           "SaaS & Software"),
    ("V058", "Slack Technologies",         "SaaS & Software"),
    ("V059", "Zoom Communications",        "SaaS & Software"),
    # professional services
    ("V060", "Harlow & Reed LLP",          "Professional Services"),
    ("V061", "Pennington Accountants",     "Professional Services"),
    ("V062", "Crestview Consulting",       "Professional Services"),
    ("V063", "Meridian HR Solutions",      "Professional Services"),
    ("V064", "TechStack Partners",         "Professional Services"),
    # office & admin
    ("V070", "Cascade Office Supplies",    "Office & Admin"),
    ("V071", "Columbia Business Interiors","Office & Admin"),
    ("V072", "NW Cleaning Services",       "Office & Admin"),
    ("V073", "Puget Sound Insurance",      "Office & Admin"),
    # warehousing
    ("V080", "Westside Fulfilment Hub",    "Warehousing & Fulfilment"),
    ("V081", "Northern Storage Partners",  "Warehousing & Fulfilment"),
    # utilities
    ("V090", "Pacific Power & Light",      "Utilities"),
    ("V091", "Metro Water Authority",      "Utilities"),
    ("V092", "CenturyLink Business",       "Utilities"),
]

# Near-duplicate vendor name variants — same underlying vendor, different spellings
NEAR_DUPLICATES = [
    ("V101", "Cascadia Olive Works LLC",   "COGS - Product",          "V001"),
    ("V102", "Pacific Salt Company",       "COGS - Product",          "V002"),
    ("V103", "Beehive Honey Coll.",        "COGS - Product",          "V003"),
    ("V104", "BoxCraft Packaging Inc",     "COGS - Packaging",        "V020"),
    ("V105", "Eco Wrap Solutions",         "COGS - Packaging",        "V021"),
    ("V106", "North Star Freight",         "COGS - Freight Out",      "V030"),
    ("V107", "Blue Line Logistics",        "COGS - Freight Out",      "V031"),
    ("V108", "Bright Signal Agency LLC",   "Marketing & Advertising", "V040"),
    ("V109", "Shopify Inc",               "SaaS & Software",          "V050"),
    ("V110", "Harlow and Reed LLP",        "Professional Services",   "V060"),
    ("V111", "Pennington & Associates",    "Professional Services",   "V061"),
    ("V112", "Cascade Office Supply",      "Office & Admin",          "V070"),
    ("V113", "Westside Fulfillment Hub",   "Warehousing & Fulfilment","V080"),
    ("V114", "Klaviyo Inc",               "SaaS & Software",          "V052"),
    ("V115", "CrestView Consulting Group", "Professional Services",   "V062"),
]

vendors_path = os.path.join(RAW_DIR, "vendor_master.csv")
with open(vendors_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["vendor_id","vendor_name","category","duplicate_of","active"])
    for v in REAL_VENDORS:
        w.writerow([v[0], v[1], v[2], "", "Y"])
    for v in NEAR_DUPLICATES:
        w.writerow([v[0], v[1], v[2], v[3], "Y"])
total_vendors = len(REAL_VENDORS) + len(NEAR_DUPLICATES)
print(f"  vendor_master.csv  — {total_vendors} rows  ({len(NEAR_DUPLICATES)} near-duplicates seeded)")

# Build lookup: vendor_id → (name, category)
vendor_lookup = {}
for v in REAL_VENDORS:
    vendor_lookup[v[0]] = (v[1], v[2])
for v in NEAR_DUPLICATES:
    vendor_lookup[v[0]] = (v[1], v[2])

# Canonical vendors only (for correct AP transactions)
canonical_vendor_ids = [v[0] for v in REAL_VENDORS]

# ── 3. AP TRANSACTIONS ─────────────────────────────────────────────────────
def account_for_category(cat):
    mapping = {
        "COGS - Product":           "5010",
        "COGS - Packaging":         "5020",
        "COGS - Freight Out":       "5030",
        "Marketing & Advertising":  "6010",
        "SaaS & Software":          "6020",
        "Professional Services":    "6030",
        "Office & Admin":           "6040",
        "Warehousing & Fulfilment": "6050",
        "Utilities":                "6060",
    }
    return mapping.get(cat, "6040")

def gen_amount(cat):
    ranges = {
        "COGS - Product":           (800,  18000),
        "COGS - Packaging":         (300,  6000),
        "COGS - Freight Out":       (150,  3500),
        "Marketing & Advertising":  (500,  12000),
        "SaaS & Software":          (29,   1200),
        "Professional Services":    (1500, 25000),
        "Office & Admin":           (50,   800),
        "Warehousing & Fulfilment": (2000, 15000),
        "Utilities":                (80,   600),
    }
    lo, hi = ranges.get(cat, (100, 2000))
    return round(random.uniform(lo, hi), 2)

ap_rows = []
invoice_counter = 10000
used_invoices = {}  # vendor_id → list of invoice numbers (for duplicates)

# Normal AP transactions (~2,100 clean rows)
for i in range(2100):
    invoice_counter += 1
    vid = random.choice(canonical_vendor_ids)
    vname, vcat = vendor_lookup[vid]
    acct = account_for_category(vcat)
    amount = gen_amount(vcat)
    d = rand_date()
    inv_num = f"INV-{invoice_counter:05d}"
    used_invoices.setdefault(vid, []).append((inv_num, amount, d))
    ap_rows.append({
        "transaction_id": f"AP-{len(ap_rows)+1:05d}",
        "date":           d.isoformat(),
        "vendor_id":      vid,
        "vendor_name":    vname,
        "account_code":   acct,
        "invoice_number": inv_num,
        "amount":         amount,
        "notes":          "",
        "_error_type":    "",
    })

# ── Seed errors (~12% of total = ~300 rows) ──────────────────────────────

# Error type 1: Exact duplicate transactions (~50)
dup_source = random.sample(ap_rows[:2000], 50)
for src in dup_source:
    dup = dict(src)
    dup["transaction_id"] = f"AP-{len(ap_rows)+1:05d}"
    dup["_error_type"] = "duplicate"
    ap_rows.append(dup)

# Error type 2: Near-duplicate vendor name used (vendor shows as alt spelling) (~80)
for _ in range(80):
    near_dupe_vendor = random.choice(NEAR_DUPLICATES)
    vid = near_dupe_vendor[0]
    vname, vcat, _ = near_dupe_vendor[1], near_dupe_vendor[2], near_dupe_vendor[3]
    invoice_counter += 1
    acct = account_for_category(vcat)
    amount = gen_amount(vcat)
    d = rand_date()
    ap_rows.append({
        "transaction_id": f"AP-{len(ap_rows)+1:05d}",
        "date":           d.isoformat(),
        "vendor_id":      vid,
        "vendor_name":    vname,
        "account_code":   acct,
        "invoice_number": f"INV-{invoice_counter:05d}",
        "amount":         amount,
        "notes":          "",
        "_error_type":    "near_duplicate_vendor",
    })

# Error type 3: Misclassified account code (~60)
for _ in range(60):
    idx = random.randint(0, 2099)
    wrong_code, _ = random.choice(MISCLASS_PAIRS)
    ap_rows.append({
        **ap_rows[idx],
        "transaction_id": f"AP-{len(ap_rows)+1:05d}",
        "account_code":   wrong_code,
        "_error_type":    "misclassified_account",
    })

# Error type 4: Missing vendor ID (~40)
for _ in range(40):
    invoice_counter += 1
    vid = random.choice(canonical_vendor_ids)
    vname, vcat = vendor_lookup[vid]
    amount = gen_amount(vcat)
    d = rand_date()
    ap_rows.append({
        "transaction_id": f"AP-{len(ap_rows)+1:05d}",
        "date":           d.isoformat(),
        "vendor_id":      "",          # ← missing
        "vendor_name":    vname,
        "account_code":   account_for_category(vcat),
        "invoice_number": f"INV-{invoice_counter:05d}",
        "amount":         amount,
        "notes":          "",
        "_error_type":    "missing_vendor_id",
    })

# Error type 5: Invalid/inconsistent date formats (~40)
BAD_DATE_FORMATS = [
    lambda d: d.strftime("%m/%d/%Y"),
    lambda d: d.strftime("%d-%m-%Y"),
    lambda d: d.strftime("%Y/%m/%d"),
    lambda d: d.strftime("%b %d %Y"),
]
for _ in range(40):
    invoice_counter += 1
    vid = random.choice(canonical_vendor_ids)
    vname, vcat = vendor_lookup[vid]
    amount = gen_amount(vcat)
    d = rand_date()
    bad_fmt = random.choice(BAD_DATE_FORMATS)
    ap_rows.append({
        "transaction_id": f"AP-{len(ap_rows)+1:05d}",
        "date":           bad_fmt(d),   # ← non-ISO date string
        "vendor_id":      vid,
        "vendor_name":    vname,
        "account_code":   account_for_category(vcat),
        "invoice_number": f"INV-{invoice_counter:05d}",
        "amount":         amount,
        "notes":          "",
        "_error_type":    "date_format",
    })

# Error type 6: Split invoices — same vendor, same week, amounts sum to round number (~30 pairs)
for _ in range(30):
    vid = random.choice(canonical_vendor_ids[:15])  # high-value vendors
    vname, vcat = vendor_lookup[vid]
    d_base = rand_date(START, date(2025, 5, 1))
    total = random.choice([1000, 2000, 2500, 5000, 7500, 10000])
    split1 = round(total * random.uniform(0.45, 0.55), 2)
    split2 = round(total - split1, 2)
    for amt in [split1, split2]:
        invoice_counter += 1
        ap_rows.append({
            "transaction_id": f"AP-{len(ap_rows)+1:05d}",
            "date":           (d_base + timedelta(days=random.randint(0,5))).isoformat(),
            "vendor_id":      vid,
            "vendor_name":    vname,
            "account_code":   account_for_category(vcat),
            "invoice_number": f"INV-{invoice_counter:05d}",
            "amount":         amt,
            "notes":          "",
            "_error_type":    "split_invoice",
        })

# Shuffle and write
random.shuffle(ap_rows)
for i, r in enumerate(ap_rows):
    r["transaction_id"] = f"AP-{i+1:05d}"

ap_path = os.path.join(RAW_DIR, "ap_transactions.csv")
fieldnames = ["transaction_id","date","vendor_id","vendor_name",
              "account_code","invoice_number","amount","notes","_error_type"]
with open(ap_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    w.writerows(ap_rows)
error_rows = sum(1 for r in ap_rows if r["_error_type"])
print(f"  ap_transactions.csv  — {len(ap_rows)} rows  ({error_rows} errors seeded, {error_rows/len(ap_rows):.1%})")

# ── 4. SUBSCRIPTION CONTRACTS ──────────────────────────────────────────────
MONTHLY_PRODUCTS = ["P001","P002","P003"]
ANNUAL_PRODUCTS  = ["P011","P012","P013"]
MONTHLY_PRICES   = {"P001":49.00, "P002":89.00, "P003":129.00}
ANNUAL_PRICES    = {"P011":499.00,"P012":949.00,"P013":1349.00}

contracts = []
events = []
event_counter = 1

for cid in range(1, 370):
    # Start date weighted toward early in the period (older cohorts bigger)
    weights = [(END - START).days - (rand_date(START, END) - START).days for _ in range(3)]
    contract_start = START + timedelta(days=random.randint(0, (date(2025,3,31)-START).days))
    is_annual = random.random() < 0.40
    if is_annual:
        pid = random.choice(ANNUAL_PRODUCTS)
        monthly_value = ANNUAL_PRICES[pid] / 12
        total_value   = ANNUAL_PRICES[pid]
        contract_end  = add_months(contract_start, 12)
    else:
        pid = random.choice(MONTHLY_PRODUCTS)
        monthly_value = MONTHLY_PRICES[pid]
        total_value   = monthly_value  # recognised each month
        contract_end  = add_months(contract_start, 1)

    # Status
    if contract_end <= END:
        # Might have renewed or churned
        churned = random.random() < 0.18
        if churned:
            status = "cancelled"
            # Cancel event mid-term for annual, or just not renewing for monthly
            if is_annual:
                cancel_offset = random.randint(1, 10)
                cancel_date = add_months(contract_start, cancel_offset)
                if cancel_date < contract_end:
                    contract_end = cancel_date
                    events.append({
                        "event_id":     f"EV-{event_counter:04d}",
                        "contract_id":  f"C-{cid:04d}",
                        "event_date":   cancel_date.isoformat(),
                        "event_type":   "cancellation",
                        "delta_amount": 0,
                        "notes":        "Customer cancellation",
                    })
                    event_counter += 1
        else:
            status = "active"
    else:
        status = "active"

    contracts.append({
        "contract_id":    f"C-{cid:04d}",
        "customer_id":    f"CUST-{cid*3+random.randint(0,100):05d}",
        "product_id":     pid,
        "start_date":     contract_start.isoformat(),
        "end_date":       contract_end.isoformat(),
        "contract_type":  "annual" if is_annual else "monthly",
        "monthly_value":  round(monthly_value, 2),
        "total_value":    round(total_value, 2),
        "status":         status,
    })

    # Upgrade / downgrade events for active annual contracts
    if is_annual and status == "active" and random.random() < 0.15:
        event_date = add_months(contract_start, random.randint(2, 9))
        if event_date < min(contract_end, END):
            upgrade = random.random() < 0.60
            delta = round(random.uniform(15, 40) * (1 if upgrade else -1), 2) * 12
            events.append({
                "event_id":     f"EV-{event_counter:04d}",
                "contract_id":  f"C-{cid:04d}",
                "event_date":   event_date.isoformat(),
                "event_type":   "upgrade" if upgrade else "downgrade",
                "delta_amount": delta,
                "notes":        "Plan change",
            })
            event_counter += 1

    # Refunds (rare)
    if random.random() < 0.05:
        refund_date = add_months(contract_start, random.randint(1, 3))
        if refund_date < min(contract_end, END):
            refund_amount = round(monthly_value * random.uniform(0.5, 1.0), 2)
            events.append({
                "event_id":     f"EV-{event_counter:04d}",
                "contract_id":  f"C-{cid:04d}",
                "event_date":   refund_date.isoformat(),
                "event_type":   "refund",
                "delta_amount": -refund_amount,
                "notes":        "Customer refund",
            })
            event_counter += 1

contracts_path = os.path.join(RAW_DIR, "subscription_contracts.csv")
with open(contracts_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["contract_id","customer_id","product_id",
                                       "start_date","end_date","contract_type",
                                       "monthly_value","total_value","status"])
    w.writeheader()
    w.writerows(contracts)

events_path = os.path.join(RAW_DIR, "contract_events.csv")
with open(events_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["event_id","contract_id","event_date",
                                       "event_type","delta_amount","notes"])
    w.writeheader()
    w.writerows(events)

print(f"  subscription_contracts.csv  — {len(contracts)} contracts")
print(f"  contract_events.csv         — {len(events)} events")

# ── 5. SALES TRANSACTIONS ──────────────────────────────────────────────────
DTC_PRODUCTS       = ["P001","P002","P003","P009","P010"]
WHOLESALE_PRODUCTS = ["P004","P005","P006","P007","P008","P009","P010"]

# Customers
DTC_CUSTOMERS       = [f"CUST-{i:05d}" for i in range(1, 601)]
WHOLESALE_CUSTOMERS = [f"WHL-{i:03d}" for i in range(1, 41)]  # concentrated — 40 wholesale buyers

# DTC seasonality: peak Q4 (Oct–Dec), secondary Q2
def dtc_weight(d):
    m = d.month
    weights = {1:0.7, 2:0.7, 3:0.8, 4:0.9, 5:0.9, 6:0.85,
               7:0.8, 8:0.8, 9:0.9, 10:1.1, 11:1.5, 12:1.6}
    return weights.get(m, 1.0)

# Wholesale seasonality: peak Q2 (restock) and Q4
def ws_weight(d):
    m = d.month
    weights = {1:0.6, 2:0.7, 3:0.9, 4:1.2, 5:1.3, 6:1.1,
               7:0.8, 8:0.8, 9:0.9, 10:1.1, 11:1.2, 12:1.0}
    return weights.get(m, 1.0)

sales = []
tx_counter = 1

# Generate DTC transactions (~6,500 normal)
d = START
while d <= END:
    daily_count = max(0, int(random.gauss(11, 3) * dtc_weight(d)))
    for _ in range(daily_count):
        pid = random.choice(DTC_PRODUCTS)
        p = PRODUCT_MAP[pid]
        qty = 1
        unit_price = p[4]
        amount = round(unit_price * qty, 2)
        hour = random.choices(range(24), weights=[1,1,1,1,1,1,2,3,4,5,6,6,6,5,5,5,6,7,8,8,7,6,4,2])[0]
        sales.append({
            "transaction_id": f"TX-{tx_counter:06d}",
            "date":           d.isoformat(),
            "channel":        "DTC",
            "customer_id":    random.choice(DTC_CUSTOMERS),
            "product_id":     pid,
            "quantity":       qty,
            "unit_price":     unit_price,
            "amount":         amount,
            "hour":           hour,
            "_error_type":    "",
        })
        tx_counter += 1
    d += timedelta(days=1)

# Generate Wholesale transactions (~1,500 normal)
d = START
while d <= END:
    # Wholesale: a few big orders per week, not daily
    if d.weekday() in [1, 3]:  # Tue/Thu order days
        daily_count = max(0, int(random.gauss(3, 1.2) * ws_weight(d)))
        for _ in range(daily_count):
            pid = random.choice(WHOLESALE_PRODUCTS)
            p = PRODUCT_MAP[pid]
            qty = random.choice([12, 24, 36, 48, 60, 120])
            unit_price = round(p[4] * random.uniform(0.70, 0.82), 2)  # wholesale discount
            amount = round(unit_price * qty, 2)
            sales.append({
                "transaction_id": f"TX-{tx_counter:06d}",
                "date":           d.isoformat(),
                "channel":        "Wholesale",
                "customer_id":    random.choice(WHOLESALE_CUSTOMERS),
                "product_id":     pid,
                "quantity":       qty,
                "unit_price":     unit_price,
                "amount":         amount,
                "hour":           random.randint(8, 17),
                "_error_type":    "",
            })
            tx_counter += 1
    d += timedelta(days=1)

normal_sales_count = len(sales)

# ── Seed anomalies (~3.5% of total) ──────────────────────────────────────

# Anomaly 1: Amount outlier — DTC orders with 10x+ normal value (~50)
for _ in range(50):
    pid = random.choice(["P002","P003"])
    p = PRODUCT_MAP[pid]
    d = rand_date()
    amount = round(p[4] * random.uniform(12, 30), 2)
    sales.append({
        "transaction_id": f"TX-{tx_counter:06d}",
        "date":           d.isoformat(),
        "channel":        "DTC",
        "customer_id":    random.choice(DTC_CUSTOMERS),
        "product_id":     pid,
        "quantity":       random.randint(12, 30),
        "unit_price":     p[4],
        "amount":         amount,
        "hour":           random.randint(8, 20),
        "_error_type":    "amount_outlier",
    })
    tx_counter += 1

# Anomaly 2: Round number amounts (possible manual entry) (~60)
for _ in range(60):
    channel = random.choice(["DTC","Wholesale"])
    pid = random.choice(DTC_PRODUCTS if channel=="DTC" else WHOLESALE_PRODUCTS)
    d = rand_date()
    amount = float(random.choice([100, 200, 500, 1000, 2000, 5000]))
    sales.append({
        "transaction_id": f"TX-{tx_counter:06d}",
        "date":           d.isoformat(),
        "channel":        channel,
        "customer_id":    random.choice(DTC_CUSTOMERS if channel=="DTC" else WHOLESALE_CUSTOMERS),
        "product_id":     pid,
        "quantity":       1,
        "unit_price":     amount,
        "amount":         amount,
        "hour":           random.randint(8, 18),
        "_error_type":    "round_number",
    })
    tx_counter += 1

# Anomaly 3: Customer velocity spike — many orders in short window (~40)
spike_customer = random.choice(DTC_CUSTOMERS)
spike_date = rand_date(START, date(2025, 4, 1))
for i in range(random.randint(8, 14)):
    pid = random.choice(DTC_PRODUCTS)
    p = PRODUCT_MAP[pid]
    d = spike_date + timedelta(hours=random.randint(0, 72))
    sales.append({
        "transaction_id": f"TX-{tx_counter:06d}",
        "date":           d.isoformat(),
        "channel":        "DTC",
        "customer_id":    spike_customer,
        "product_id":     pid,
        "quantity":       1,
        "unit_price":     p[4],
        "amount":         p[4],
        "hour":           d.hour if isinstance(d, datetime) else random.randint(0, 23),
        "_error_type":    "velocity_spike",
    })
    tx_counter += 1

# Anomaly 4: Off-hours wholesale transactions (~30)
for _ in range(30):
    pid = random.choice(WHOLESALE_PRODUCTS)
    p = PRODUCT_MAP[pid]
    qty = random.choice([12, 24, 36])
    unit_price = round(p[4] * 0.75, 2)
    d = rand_date()
    off_hour = random.choice([0,1,2,3,22,23])
    sales.append({
        "transaction_id": f"TX-{tx_counter:06d}",
        "date":           d.isoformat(),
        "channel":        "Wholesale",
        "customer_id":    random.choice(WHOLESALE_CUSTOMERS),
        "product_id":     pid,
        "quantity":       qty,
        "unit_price":     unit_price,
        "amount":         round(unit_price * qty, 2),
        "hour":           off_hour,
        "_error_type":    "off_hours",
    })
    tx_counter += 1

# Anomaly 5: Negative margin (sold below standard cost) (~20)
for _ in range(20):
    pid = random.choice(WHOLESALE_PRODUCTS)
    p = PRODUCT_MAP[pid]
    cost = p[3]
    bad_price = round(cost * random.uniform(0.50, 0.95), 2)  # below cost
    qty = random.choice([6, 12, 24])
    d = rand_date()
    sales.append({
        "transaction_id": f"TX-{tx_counter:06d}",
        "date":           d.isoformat(),
        "channel":        "Wholesale",
        "customer_id":    random.choice(WHOLESALE_CUSTOMERS),
        "product_id":     pid,
        "quantity":       qty,
        "unit_price":     bad_price,
        "amount":         round(bad_price * qty, 2),
        "hour":           random.randint(9, 17),
        "_error_type":    "negative_margin",
    })
    tx_counter += 1

# Renumber and shuffle
random.shuffle(sales)
for i, r in enumerate(sales):
    r["transaction_id"] = f"TX-{i+1:06d}"

sales_path = os.path.join(RAW_DIR, "sales_transactions.csv")
fieldnames = ["transaction_id","date","channel","customer_id","product_id",
              "quantity","unit_price","amount","hour","_error_type"]
with open(sales_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fieldnames)
    w.writeheader()
    w.writerows(sales)

anomaly_count = sum(1 for r in sales if r["_error_type"])
print(f"  sales_transactions.csv  — {len(sales)} rows  ({anomaly_count} anomalies seeded, {anomaly_count/len(sales):.1%})")
print(f"\nAll raw data written to {RAW_DIR}/")
