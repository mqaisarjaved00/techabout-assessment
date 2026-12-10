import csv
import re
import sys
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation
from collections import defaultdict, Counter

OUTPUT_COLUMNS = [
    "record_id",
    "customer_id",
    "domain",
    "service",
    "billing_cycle_months",
    "amount_pkr",
    "registered_on",
    "renews_on",
    "status",
    "contact_email"
]

VALID_STATUSES = {
    "active": "Active",
    "pending": "Pending",
    "suspended": "Suspended",
    "cancelled": "Cancelled",
    "refunded": "Refunded",
    "expired": "Expired"
}

def parse_date(value):
    if value is None or not str(value).strip():
        return None
    s = str(value).strip()
    formats = [
        "%Y-%m-%d",
        "%d-%b-%Y",
        "%b %d, %Y",
        "%d %B %Y",
        "%d-%m-%Y",
        "%Y/%m/%d"
    ]
    for fmt in formats:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if match:
        a, b, year = map(int, match.groups())
        if a > 12:
            day, month = a, b
        elif b > 12:
            month, day = a, b
        else:
            month, day = a, b
        try:
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            return None
    return None

def parse_money(value):
    if value is None or not str(value).strip():
        return None, "Missing amount"
    s = str(value).strip()
    if re.search(r"\bUSD\b|\$", s, flags=re.I):
        return None, "Foreign currency (USD)"
    negative = s.startswith("(") and s.endswith(")")
    if negative:
        s = s[1:-1].strip()
    s = re.sub(r"(?i)\b(?:PKR|Rs)\.?\s*|‑", "", s)
    s = s.replace(",", "").replace("/-", "").strip()
    try:
        amount = Decimal(s)
        if negative:
            amount = -amount
        return f"{amount:.2f}", None
    except InvalidOperation:
        return None, "Unparseable amount"

def normalize_domain(value):
    if value is None or not str(value).strip():
        return None
    s = str(value).strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = re.split(r"[/?#]", s, maxsplit=1)[0]
    if s.startswith("www."):
        s = s[4:]
    s = s.rstrip(".")
    label = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
    if not s or not re.fullmatch(label + r"(?:\." + label + r")+", s):
        return None
    return s

def normalize_cycle(value):
    if value is None or not str(value).strip():
        return None
    s = str(value).strip().lower()
    mapping = {
        "monthly": 1,
        "1": 1,
        "1 month": 1,
        "quarterly": 3,
        "3": 3,
        "3 months": 3,
        "6": 6,
        "6 months": 6,
        "semiannual": 6,
        "semi-annual": 6,
        "12": 12,
        "12 months": 12,
        "annual": 12,
        "annually": 12,
        "yearly": 12,
        "1 year": 12
    }
    return mapping.get(s)

def normalize_service(value):
    if value is None or not str(value).strip():
        return None
    s = str(value).strip().lower()
    mapping = {
        "ssl": "SSL",
        "hosting": "Hosting",
        "domain": "Domain",
        "email": "Email",
        "maintenance": "Maintenance"
    }
    return mapping.get(s, s.title())

def normalize_status(value):
    if value is None or not str(value).strip():
        return "Unknown"
    return VALID_STATUSES.get(str(value).strip().lower(), "Unknown")

def normalize_email(value):
    if value is None or not str(value).strip():
        return None
    s = str(value).strip().lower()
    pattern = r"^[^\s@]+@[^\s@]+\.[^\s@]+$"
    if re.fullmatch(pattern, s):
        return s
    return None

def clean_file(input_path):
    issues = []
    cleaned_rows = []
    flagged_ids = set()
    dropped_ids = set()

    with open(input_path, newline="", encoding="latin1") as f:
        raw_rows = list(csv.DictReader(f))

    def issue(row, field, raw, problem, action, flag=True):
        issues.append({
            "record_id": row.get("record_id", ""),
            "field": field,
            "raw_value": "" if raw is None else str(raw),
            "problem": problem,
            "action_taken": action
        })
        if flag and row.get("record_id"):
            flagged_ids.add(row["record_id"])

    for raw in raw_rows:
        rid = raw.get("record_id", "")
        domain = normalize_domain(raw.get("domain"))
        service = normalize_service(raw.get("service"))
        cycle = normalize_cycle(raw.get("billing_cycle"))
        amount, money_problem = parse_money(raw.get("amount"))
        registered = parse_date(raw.get("registered_on"))
        renews = parse_date(raw.get("renews_on"))
        status = normalize_status(raw.get("status"))
        email = normalize_email(raw.get("contact_email"))

        changes = [
            ("domain", raw.get("domain"), domain, "Domain normalized"),
            ("service", raw.get("service"), service, "Service standardized"),
            ("billing_cycle", raw.get("billing_cycle"), cycle, "Cycle converted"),
            ("amount", raw.get("amount"), amount, "Amount parsed"),
            ("registered_on", raw.get("registered_on"), registered, "Date converted"),
            ("renews_on", raw.get("renews_on"), renews, "Date converted"),
            ("status", raw.get("status"), status, "Status standardized"),
            ("contact_email", raw.get("contact_email"), email, "Email normalized")
        ]

        for field, old, new, description in changes:
            old_s = "" if old is None else str(old).strip()
            new_s = "" if new is None else str(new)
            if old_s != new_s:
                issue(raw, field, old, description, f"Changed to {new_s or 'blank'}", flag=False)

        if not domain:
            issue(raw, "domain", raw.get("domain"), "Missing or invalid domain", "Dropped row: canonical domain is required")
        if not renews:
            issue(raw, "renews_on", raw.get("renews_on"), "Missing or impossible renewal date", "Dropped row: renewal date is required")
        if not registered and raw.get("registered_on"):
            issue(raw, "registered_on", raw.get("registered_on"), "Invalid registration date", "Set registration date blank; retained row")
        if money_problem:
            issue(raw, "amount", raw.get("amount"), money_problem, "Set amount_pkr blank; exclude from payable total")
        if raw.get("contact_email") and not email:
            issue(raw, "contact_email", raw.get("contact_email"), "Invalid email format", "Set contact_email blank")
        elif not raw.get("contact_email"):
            issue(raw, "contact_email", raw.get("contact_email"), "Missing email", "Set contact_email blank")
        if cycle is None:
            issue(raw, "billing_cycle", raw.get("billing_cycle"), "Unknown billing cycle", "Set billing_cycle_months blank")
        if status == "Unknown":
            issue(raw, "status", raw.get("status"), "Unknown or missing status", "Set status to Unknown")
        if amount is not None and Decimal(amount) == 0:
            issue(raw, "amount", raw.get("amount"), "Zero-value renewal", "Retain as zero; exclude from positive payable total")
        if amount is not None and Decimal(amount) < 0 and status != "Refunded":
            issue(raw, "amount", raw.get("amount"), "Negative amount on non-refunded record", "Retain and flag for review")
        if registered and renews and registered > renews:
            issue(raw, "registered_on", raw.get("registered_on"), "Registration date is after renewal date", "Retain dates but flag chronology")

        if not domain or not renews:
            dropped_ids.add(rid)
            continue

        cleaned_rows.append({
            "record_id": rid,
            "customer_id": (raw.get("customer_id") or "").strip(),
            "domain": domain,
            "service": service or "Unknown",
            "billing_cycle_months": cycle if cycle is not None else "",
            "amount_pkr": amount if amount is not None else "",
            "registered_on": registered or "",
            "renews_on": renews,
            "status": status,
            "contact_email": email or ""
        })

    groups = defaultdict(list)
    for row in cleaned_rows:
        key = (
            row["customer_id"],
            row["domain"],
            row["service"],
            row["billing_cycle_months"],
            row["registered_on"],
            row["renews_on"],
            row["status"],
            row["contact_email"]
        )
        groups[key].append(row)

    final_rows = []
    for key, group in groups.items():
        if len(group) == 1:
            final_rows.extend(group)
            continue
        amounts = {r["amount_pkr"] for r in group}
        if len(amounts) == 1:
            keeper = sorted(group, key=lambda r: r["record_id"])[0]
            final_rows.append(keeper)
            for duplicate in group:
                if duplicate is not keeper:
                    issues.append({
                        "record_id": duplicate["record_id"],
                        "field": "record",
                        "raw_value": str(duplicate),
                        "problem": f"Duplicate of {keeper['record_id']} after normalization",
                        "action_taken": f"Merged into {keeper['record_id']}"
                    })
                    dropped_ids.add(duplicate["record_id"])
        else:
            final_rows.extend(group)
            for row in group:
                issues.append({
                    "record_id": row["record_id"],
                    "field": "amount_pkr",
                    "raw_value": row["amount_pkr"],
                    "problem": "Potential duplicate with conflicting amounts",
                    "action_taken": "Retained both; flagged for manual verification"
                })
                flagged_ids.add(row["record_id"])

    status_totals = Counter()
    status_counts = Counter()
    for row in final_rows:
        status_counts[row["status"]] += 1
        if row["amount_pkr"] != "":
            status_totals[row["status"]] += Decimal(row["amount_pkr"])

    output_dir = Path(input_path).parent
    with open(output_dir / "clean.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(final_rows)

    issue_columns = [
        "record_id",
        "field",
        "raw_value",
        "problem",
        "action_taken"
    ]
    with open(output_dir / "issues.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=issue_columns)
        writer.writeheader()
        writer.writerows(issues)

    print("\n========== CLEANING SUMMARY ==========")
    print("Rows in:", len(raw_rows))
    print("Kept:", len(final_rows))
    print("Dropped/merged record IDs:", len(dropped_ids))
    print("Flagged records:", len(flagged_ids))
    print("\nTotals by status (PKR):")
    for status in sorted(status_counts):
        print(f"{status}: {status_counts[status]} records | PKR {status_totals[status]:,.2f}")
    print("\nCreated clean.csv and issues.csv in the active directory.")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python clean.py renewals_raw.csv")
        sys.exit(1)
    clean_file(sys.argv[1])
