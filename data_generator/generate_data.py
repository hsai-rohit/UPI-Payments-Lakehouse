"""Fill PostgreSQL with fake customers, merchants, payments and complaints.

Run from the repository root:

    python data_generator/generate_data.py

Every run drops the four tables and builds them again. The same seed always gives
the same data. All names, banks and UPI IDs are made up.
"""

import argparse
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg

SCHEMA_FILE = Path(__file__).parent.parent / "sql" / "create_tables.sql"

INDIA = timezone(timedelta(hours=5, minutes=30))
END = datetime(2026, 12, 26, tzinfo=INDIA)  # the data stops here
DAYS = 90
START = END - timedelta(days=DAYS)

FIRST_NAMES = ["Aarav", "Aditi", "Ananya", "Arjun", "Deepa", "Farhan", "Harpreet", "Ishaan",
               "Joseph", "Kavya", "Lakshmi", "Meera", "Nikhil", "Priya", "Rahul", "Sana",
               "Suresh", "Tanvi", "Vikram", "Zoya"]
LAST_NAMES = ["Bose", "Das", "Fernandes", "Gupta", "Iyer", "Joshi", "Khan", "Menon", "Nair",
              "Patel", "Rao", "Reddy", "Sharma", "Singh", "Verma"]
CITIES = [("Hyderabad", "Telangana"), ("Bengaluru", "Karnataka"), ("Mumbai", "Maharashtra"),
          ("Pune", "Maharashtra"), ("Chennai", "Tamil Nadu"), ("Delhi", "Delhi"),
          ("Kolkata", "West Bengal"), ("Ahmedabad", "Gujarat"), ("Jaipur", "Rajasthan"),
          ("Kochi", "Kerala")]
BANKS = ["Bluepeak Bank", "Lotus National Bank", "Riverstone Bank", "Sunrise Bank", "Unity Trust Bank"]

# category: (smallest usual amount, largest usual amount) in rupees
CATEGORIES = {"Grocery": (50, 3000), "Food": (80, 1500), "Fuel": (100, 4000),
              "Pharmacy": (50, 2500), "Fashion": (300, 8000), "Electronics": (500, 60000),
              "Travel": (200, 25000), "Recharge": (99, 999)}
SHOP_WORDS = ["Anand", "Balaji", "City", "Galaxy", "Ganesh", "Green", "Metro", "Modern",
              "Royal", "Star"]

# reason: how common it is
FAILURE_REASONS = {"INSUFFICIENT_FUNDS": 35, "WRONG_PIN": 25, "BANK_SERVER_DOWN": 20,
                   "TIMEOUT": 15, "LIMIT_EXCEEDED": 5}

# How busy each hour of the day is, from midnight to 11 PM.
HOUR_WEIGHTS = [1, 1, 1, 1, 1, 2, 4, 6, 8, 9, 10, 11, 13, 12, 9, 8, 9, 11, 14, 16, 15, 11, 6, 3]

# One bank has a bad evening, so the dashboard has a real incident to find.
OUTAGE_BANK = "Riverstone Bank"
OUTAGE_START = END - timedelta(days=20) + timedelta(hours=18)
OUTAGE_END = OUTAGE_START + timedelta(hours=4)

COMPLAINT_TEXTS = {
    "FAILED": ["Payment of Rs {amount} to {merchant} failed but money was debited from my account.",
               "My payment to {merchant} failed and I have not got my refund yet. Please help.",
               "Paisa kat gaya but payment failed. Rs {amount} wapas chahiye.",
               "App keeps showing payment failed for {merchant}. I tried three times."],
    "PENDING": ["Rs {amount} to {merchant} is stuck on pending. Did it go through or not?",
                "Payment is still pending and the shop is asking me to pay again. Very urgent."],
    "SUCCESS": ["I paid Rs {amount} to {merchant} but the shop says they did not receive it.",
                "I was charged twice at {merchant}. Please refund one payment.",
                "I do not recognise this payment of Rs {amount} to {merchant}. Please block my account.",
                "Returned my order to {merchant} but the refund has not come."],
}
COMPLAINT_CHANCE = {"FAILED": 0.12, "PENDING": 0.20, "SUCCESS": 0.006}


def random_time(rng, start, end):
    return start + timedelta(seconds=rng.randrange(int((end - start).total_seconds())))


def make_customers(rng, count):
    customers = []
    for number in range(1, count + 1):
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        city, state = rng.choice(CITIES)
        handle = f"{first}.{last}{number}".lower()
        joined = random_time(rng, START - timedelta(days=700), START)
        customers.append({
            "customer_id": f"C{number:06}", "full_name": f"{first} {last}",
            "email": f"{handle}@example.com", "upi_id": f"{handle}@demoupi",
            "bank_name": rng.choice(BANKS), "city": city, "state": state,
            "created_at": joined, "updated_at": joined,
        })
    return customers


def make_merchants(rng, count):
    merchants = []
    for number in range(1, count + 1):
        category = rng.choice(list(CATEGORIES))
        city, state = rng.choice(CITIES)
        joined = random_time(rng, START - timedelta(days=700), START)
        merchants.append({
            "merchant_id": f"M{number:05}",
            "merchant_name": f"{rng.choice(SHOP_WORDS)} {category} {number}",
            "category": category, "upi_id": f"shop{number}@demoupi",
            "city": city, "state": state, "created_at": joined, "updated_at": joined,
        })
    return merchants


def make_payments(rng, count, customers, merchants):
    # A few shops get most of the payments, and about one shop in ten fails more often.
    popularity = [rng.paretovariate(1.2) for _ in merchants]
    extra_failure = {m["merchant_id"]: 0.12 if rng.random() < 0.10 else 0 for m in merchants}

    payments = []
    for number in range(1, count + 1):
        customer = rng.choice(customers)
        merchant = rng.choices(merchants, weights=popularity)[0]
        low, high = CATEGORIES[merchant["category"]]
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
        started = START + timedelta(days=rng.randrange(DAYS), hours=hour,
                                    seconds=rng.randrange(3600))
        in_outage = (customer["bank_name"] == OUTAGE_BANK
                     and OUTAGE_START <= started < OUTAGE_END)

        failure_chance = 0.70 if in_outage else 0.05 + extra_failure[merchant["merchant_id"]]
        reason = None
        if rng.random() < failure_chance:
            status = "FAILED"
            reason = ("BANK_SERVER_DOWN" if in_outage else
                      rng.choices(list(FAILURE_REASONS), weights=FAILURE_REASONS.values())[0])
        else:
            status = "PENDING" if rng.random() < 0.02 else "SUCCESS"

        finished = None if status == "PENDING" else started + timedelta(seconds=rng.randint(1, 30))
        payments.append({
            "payment_id": f"P{number:08}", "customer_id": customer["customer_id"],
            "merchant_id": merchant["merchant_id"],
            # triangular() leans towards small amounts, as everyday spending does
            "amount": round(rng.triangular(low, high, low), 2),
            "status": status, "failure_reason": reason,
            "initiated_at": started, "completed_at": finished,
            "updated_at": finished or started,
        })
    return payments


def make_complaints(rng, payments, merchants):
    names = {m["merchant_id"]: m["merchant_name"] for m in merchants}
    complaints = []
    for payment in payments:
        if rng.random() >= COMPLAINT_CHANCE[payment["status"]]:
            continue
        created = payment["initiated_at"] + timedelta(minutes=rng.randint(5, 2 * 24 * 60))
        if created >= END:
            continue
        resolved = created + timedelta(hours=rng.randint(2, 10 * 24))
        if resolved >= END or rng.random() < 0.15:
            resolved = None  # still open
        text = rng.choice(COMPLAINT_TEXTS[payment["status"]])
        complaints.append({
            "complaint_id": f"T{len(complaints) + 1:06}", "payment_id": payment["payment_id"],
            "customer_id": payment["customer_id"],
            "channel": rng.choices(["APP", "EMAIL", "PHONE"], weights=[6, 2, 2])[0],
            "complaint_text": text.format(amount=payment["amount"],
                                          merchant=names[payment["merchant_id"]]),
            "status": "RESOLVED" if resolved else "OPEN",
            "created_at": created, "resolved_at": resolved, "updated_at": resolved or created,
        })
    return complaints


def add_problems(rng, customers, payments, complaints):
    """Damage the clean data on purpose and return how many rows got each problem."""
    counts = {}

    # Problems in single payments. The groups never overlap, so the counts stay exact.
    group = max(1, len(payments) // 500)  # 0.2% of payments for each problem
    victims = rng.sample(payments, group * 5)
    for payment in victims[:group]:
        payment["amount"] = -payment["amount"]
    for payment in victims[group:group * 2]:
        payment["customer_id"] = None
    for payment in victims[group * 2:group * 3]:
        payment["merchant_id"] = "M99999"
    for payment in victims[group * 3:group * 4]:
        payment["initiated_at"] += timedelta(days=3650)
    for payment in victims[group * 4:]:
        payment["status"] = f" {payment['status'].lower()} "
    for name in ["negative amount", "missing customer", "unknown merchant", "future date",
                 "untidy status"]:
        counts[f"payments: {name}"] = group

    # The same payment sent twice, for example after a network retry.
    damaged = {payment["payment_id"] for payment in victims}
    good = [p for p in payments if p["payment_id"] not in damaged]
    copies = [dict(p) for p in rng.sample(good, len(payments) // 100)]
    counts["payments: exact duplicate"] = len(copies)

    # A pending payment that finished later arrives as a second, newer row.
    updates = []
    for payment in good:
        finished = payment["initiated_at"] + timedelta(minutes=rng.randint(10, 24 * 60))
        if payment["status"] == "PENDING" and finished < END and rng.random() < 0.8:
            updates.append({**payment, "status": "SUCCESS", "completed_at": finished,
                            "updated_at": finished})
    counts["payments: newer version"] = len(updates)
    payments += copies + updates

    # A customer who moved city also has an old row and a newer one.
    moved = []
    for customer in rng.sample(customers, len(customers) // 50):
        city, state = rng.choice([c for c in CITIES if c[0] != customer["city"]])
        moved.append({**customer, "city": city, "state": state,
                      "updated_at": random_time(rng, START, END)})
    counts["customers: newer version"] = len(moved)
    customers += moved

    blank = rng.sample(complaints, len(complaints) // 50)
    for complaint in blank:
        complaint["complaint_text"] = ""
    counts["complaints: empty text"] = len(blank)
    return counts


def make_data(seed=42, customers=2000, merchants=200, payments=50000):
    """Return ({table name: list of rows}, {problem: number of rows})."""
    rng = random.Random(seed)
    customer_rows = make_customers(rng, customers)
    merchant_rows = make_merchants(rng, merchants)
    payment_rows = make_payments(rng, payments, customer_rows, merchant_rows)
    complaint_rows = make_complaints(rng, payment_rows, merchant_rows)
    problems = add_problems(rng, customer_rows, payment_rows, complaint_rows)
    tables = {"customers": customer_rows, "merchants": merchant_rows,
              "payments": payment_rows, "complaints": complaint_rows}
    return tables, problems


def load(conn, tables):
    """Create the tables and copy the rows in. The caller decides when to commit."""
    conn.execute(SCHEMA_FILE.read_text())
    with conn.cursor() as cursor:
        for table, rows in tables.items():
            columns = list(rows[0])
            # COPY sends all rows in one stream, which is much faster than many INSERTs.
            with cursor.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
                for row in rows:
                    copy.write_row([row[column] for column in columns])


def main():
    parser = argparse.ArgumentParser(description="Fill PostgreSQL with fake UPI data.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--payments", type=int, default=50000)
    args = parser.parse_args()
    if args.payments < 1000:
        parser.error("--payments must be at least 1000")

    tables, problems = make_data(seed=args.seed, payments=args.payments)
    # Leaving this block commits. An error inside it undoes everything.
    with psycopg.connect() as conn:
        load(conn, tables)

    print("Rows loaded")
    for table, rows in tables.items():
        print(f"  {table:<28}{len(rows):>7,}")
    print("Problems added on purpose")
    for problem, count in problems.items():
        print(f"  {problem:<28}{count:>7,}")


if __name__ == "__main__":
    main()
