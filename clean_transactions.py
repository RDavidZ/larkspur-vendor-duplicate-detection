"""
clean_transactions.py
=====================
Stage 1 of the Larkspur pipeline: cleans ap_transactions.csv.

Validation rules (mirrors audit exception testing):
  1. Date normalisation — parse non-ISO date strings to ISO 8601
  2. Missing vendor ID — attempt resolution via vendor_name lookup
  3. Account code validation — flag codes that don't match vendor category
  4. Duplicate detection — exact match on (vendor_id, invoice_number, amount)

Every modification is written to ap_exceptions.csv with:
  - original value
  - corrected value
  - rule that triggered the change

Output:
  data/clean/ap_transactions_clean.csv
  data/clean/ap_exceptions.csv
  data/clean/data_quality_report.json
"""

import csv, json, os, re
from datetime import date, datetime

BASE      = os.path.dirname(os.path.abspath(__file__))
RAW_DIR   = os.path.join(BASE, "data", "raw")
CLEAN_DIR = os.path.join(BASE, "data", "clean")
os.makedirs(CLEAN_DIR, exist_ok=True)

# ── load reference data ────────────────────────────────────────────────────
def load_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))

vendors  = load_csv(os.path.join(RAW_DIR, "vendor_master.csv"))
ap_raw   = load_csv(os.path.join(RAW_DIR, "ap_transactions.csv"))

# Build lookup: vendor_name (normalised) → vendor_id
def normalise_vendor(name):
    name = name.upper().strip()
    name = re.sub(r'\b(LLC|INC|LTD|CO|CORP|GROUP|PARTNERS|ASSOCIATES|&)\b', '', name)
    name = re.sub(r'[^A-Z0-9 ]', '', name)
    return re.sub(r'\s+', ' ', name).strip()

vendor_name_to_id = {}
vendor_id_to_cat  = {}
for v in vendors:
    vendor_id_to_cat[v["vendor_id"]] = v["category"]
    norm = normalise_vendor(v["vendor_name"])
    vendor_name_to_id[norm] = v["vendor_id"]

# Correct account code per category
CATEGORY_TO_ACCOUNT = {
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

# ── date parsing ───────────────────────────────────────────────────────────
DATE_FMTS = [
    "%Y-%m-%d",   # ISO (already correct)
    "%m/%d/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%b %d %Y",
    "%B %d %Y",
    "%d/%m/%Y",
]

def parse_date(s):
    s = s.strip()
    for fmt in DATE_FMTS:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None

# ── main cleaning pass ─────────────────────────────────────────────────────
clean_rows  = []
exceptions  = []
exc_counter = 1

stats = {
    "input_rows":              len(ap_raw),
    "date_normalised":         0,
    "vendor_id_resolved":      0,
    "account_code_corrected":  0,
    "duplicates_removed":      0,
    "rows_with_any_exception": 0,
    "output_rows":             0,
}

seen_keys   = {}  # (vendor_id, invoice_number, amount) → transaction_id
dup_tx_ids  = set()

# First pass: detect duplicates
for row in ap_raw:
    key = (row["vendor_id"], row["invoice_number"], row["amount"])
    if key in seen_keys:
        dup_tx_ids.add(row["transaction_id"])
    else:
        seen_keys[key] = row["transaction_id"]

# Second pass: clean
for row in ap_raw:
    r        = dict(row)
    modified = False
    exc_types = []

    # Rule 1: Remove duplicate rows
    if row["transaction_id"] in dup_tx_ids:
        exceptions.append({
            "exception_id":    f"EX-{exc_counter:05d}",
            "transaction_id":  row["transaction_id"],
            "rule":            "duplicate_transaction",
            "field":           "transaction_id",
            "original_value":  row["transaction_id"],
            "corrected_value": "REMOVED",
            "notes":           f"Duplicate of {seen_keys[(row['vendor_id'],row['invoice_number'],row['amount'])]}",
        })
        exc_counter += 1
        stats["duplicates_removed"] += 1
        continue  # exclude from clean file

    # Rule 2: Date normalisation
    parsed = parse_date(r["date"])
    if parsed is None:
        exceptions.append({
            "exception_id":    f"EX-{exc_counter:05d}",
            "transaction_id":  r["transaction_id"],
            "rule":            "invalid_date",
            "field":           "date",
            "original_value":  r["date"],
            "corrected_value": "UNPARSEABLE",
            "notes":           "Could not parse date — row flagged for manual review",
        })
        exc_counter += 1
        # Keep the row but mark date as null for downstream
        r["date"] = ""
        modified = True
        exc_types.append("invalid_date")
    else:
        iso = parsed.isoformat()
        if iso != r["date"]:
            exceptions.append({
                "exception_id":    f"EX-{exc_counter:05d}",
                "transaction_id":  r["transaction_id"],
                "rule":            "date_format_normalised",
                "field":           "date",
                "original_value":  r["date"],
                "corrected_value": iso,
                "notes":           "Date string normalised to ISO 8601",
            })
            exc_counter += 1
            r["date"] = iso
            modified = True
            exc_types.append("date_normalised")
            stats["date_normalised"] += 1

    # Rule 3: Missing vendor ID — resolve via name lookup
    if not r["vendor_id"].strip():
        norm = normalise_vendor(r["vendor_name"])
        resolved = vendor_name_to_id.get(norm)
        if resolved:
            exceptions.append({
                "exception_id":    f"EX-{exc_counter:05d}",
                "transaction_id":  r["transaction_id"],
                "rule":            "missing_vendor_id_resolved",
                "field":           "vendor_id",
                "original_value":  "",
                "corrected_value": resolved,
                "notes":           f"Resolved via vendor_name match: '{r['vendor_name']}'",
            })
            exc_counter += 1
            r["vendor_id"] = resolved
            modified = True
            exc_types.append("vendor_id_resolved")
            stats["vendor_id_resolved"] += 1
        else:
            exceptions.append({
                "exception_id":    f"EX-{exc_counter:05d}",
                "transaction_id":  r["transaction_id"],
                "rule":            "missing_vendor_id_unresolved",
                "field":           "vendor_id",
                "original_value":  "",
                "corrected_value": "UNRESOLVED",
                "notes":           f"Could not resolve vendor: '{r['vendor_name']}' — manual review required",
            })
            exc_counter += 1
            exc_types.append("vendor_id_unresolved")

    # Rule 4: Account code validation
    cat = vendor_id_to_cat.get(r["vendor_id"])
    if cat:
        expected_code = CATEGORY_TO_ACCOUNT.get(cat)
        if expected_code and r["account_code"] != expected_code:
            exceptions.append({
                "exception_id":    f"EX-{exc_counter:05d}",
                "transaction_id":  r["transaction_id"],
                "rule":            "account_code_corrected",
                "field":           "account_code",
                "original_value":  r["account_code"],
                "corrected_value": expected_code,
                "notes":           f"Account {r['account_code']} incorrect for vendor category '{cat}' — corrected to {expected_code}",
            })
            exc_counter += 1
            r["account_code"] = expected_code
            modified = True
            exc_types.append("account_corrected")
            stats["account_code_corrected"] += 1

    if modified or exc_types:
        stats["rows_with_any_exception"] += 1

    # Drop the internal _error_type column before writing clean output
    r.pop("_error_type", None)
    clean_rows.append(r)

stats["output_rows"] = len(clean_rows)

# ── write outputs ──────────────────────────────────────────────────────────
clean_fields = ["transaction_id","date","vendor_id","vendor_name",
                "account_code","invoice_number","amount","notes"]
clean_path = os.path.join(CLEAN_DIR, "ap_transactions_clean.csv")
with open(clean_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=clean_fields)
    w.writeheader()
    w.writerows(clean_rows)

exc_path = os.path.join(CLEAN_DIR, "ap_exceptions.csv")
with open(exc_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["exception_id","transaction_id","rule",
                                       "field","original_value","corrected_value","notes"])
    w.writeheader()
    w.writerows(exceptions)

# Exception rate for stopping threshold (configurable: 5%)
exception_rate = stats["rows_with_any_exception"] / stats["input_rows"]
stats["exception_rate"]          = round(exception_rate, 4)
stats["exception_rate_pct"]      = f"{exception_rate:.1%}"
stats["threshold_breach"]        = exception_rate > 0.05
stats["threshold"]               = "5.0%"
stats["exceptions_written"]      = len(exceptions)

report_path = os.path.join(CLEAN_DIR, "data_quality_report.json")
with open(report_path, "w") as f:
    json.dump(stats, f, indent=2)

print("Data quality report")
print("===================")
print(f"  Input rows:               {stats['input_rows']:,}")
print(f"  Duplicates removed:       {stats['duplicates_removed']:,}")
print(f"  Dates normalised:         {stats['date_normalised']:,}")
print(f"  Vendor IDs resolved:      {stats['vendor_id_resolved']:,}")
print(f"  Account codes corrected:  {stats['account_code_corrected']:,}")
print(f"  Output rows:              {stats['output_rows']:,}")
print(f"  Exception rate:           {stats['exception_rate_pct']}")
print(f"  Threshold breach (>5%):   {stats['threshold_breach']}")
print(f"\nOutputs written to {CLEAN_DIR}/")
