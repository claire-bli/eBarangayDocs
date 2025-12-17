"""Seed sample data for eBarangayDocs.

This uses the existing app context and helper functions to insert sample
users, certificate requests, logs, and payments. It is idempotent for users
(ON DUPLICATE KEY UPDATE) and reuses request IDs mapped from CR001 -> 1 etc.

Run from project root:
    python hey/scripts/seed_sample_data.py

Or with virtual environment:
    .venv/Scripts/python.exe hey/scripts/seed_sample_data.py

Requires MySQL reachable via DB_* env vars and the schema already created.
"""
import os
import sys
import pathlib
import datetime as dt

# Ensure app module is importable when running as a script
ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from app import app, get_db, ensure_certificate_type, initialize
from werkzeug.security import generate_password_hash

# Sample residents
RESIDENTS = [
    {"id": "R001", "first": "Juan", "last": "Dela Cruz", "email": "juan.delacruz@example.com", "password": "Demo123!", "address": "#101 Purok 1 Santol Mataasnakhoy Batangas"},
    {"id": "R002", "first": "Maria", "last": "Santos", "email": "maria.santos@example.com", "password": "Demo123!", "address": "#102 Purok 2 Santol Mataasnakhoy Batangas"},
    {"id": "R003", "first": "Pedro", "last": "Ramos", "email": "pedro.ramos@example.com", "password": "Demo123!", "address": "#103 Purok 3 Santol Mataasnakhoy Batangas"},
    {"id": "R004", "first": "Ana", "last": "Garcia", "email": "ana.garcia@example.com", "password": "Demo123!", "address": "#104 Purok 4 Santol Mataasnakhoy Batangas"},
    {"id": "R005", "first": "Luis", "last": "Torres", "email": "luis.torres@example.com", "password": "Demo123!", "address": "#105 Purok 5 Santol Mataasnakhoy Batangas"},
    {"id": "R006", "first": "Jenny", "last": "Lopez", "email": "jenny.lopez@example.com", "password": "Demo123!", "address": "#106 Purok 6 Santol Mataasnakhoy Batangas"},
    {"id": "R007", "first": "Mark", "last": "Reyes", "email": "mark.reyes@example.com", "password": "Demo123!", "address": "#107 Purok 7 Santol Mataasnakhoy Batangas"},
    {"id": "R008", "first": "Karen", "last": "Fernandez", "email": "karen.fernandez@example.com", "password": "Demo123!", "address": "#108 Purok 1 Santol Mataasnakhoy Batangas"},
    {"id": "R009", "first": "Rico", "last": "Mendoza", "email": "rico.mendoza@example.com", "password": "Demo123!", "address": "#109 Purok 2 Santol Mataasnakhoy Batangas"},
    {"id": "R010", "first": "Grace", "last": "Bautista", "email": "grace.bautista@example.com", "password": "Demo123!", "address": "#110 Purok 3 Santol Mataasnakhoy Batangas"},
    {"id": "R011", "first": "Carlos", "last": "Lim", "email": "carlos.lim@example.com", "password": "Demo123!", "address": "#111 Purok 4 Santol Mataasnakhoy Batangas"},
    {"id": "R012", "first": "Sofia", "last": "Marquez", "email": "sofia.marquez@example.com", "password": "Demo123!", "address": "#112 Purok 5 Santol Mataasnakhoy Batangas"},
    {"id": "R013", "first": "Leo", "last": "Gonzales", "email": "leo.gonzales@example.com", "password": "Demo123!", "address": "#113 Purok 6 Santol Mataasnakhoy Batangas"},
    {"id": "R014", "first": "Paula", "last": "Nieves", "email": "paula.nieves@example.com", "password": "Demo123!", "address": "#114 Purok 7 Santol Mataasnakhoy Batangas"},
    {"id": "R015", "first": "Eric", "last": "Villanueva", "email": "eric.villanueva@example.com", "password": "Demo123!", "address": "#115 Purok 1 Santol Mataasnakhoy Batangas"},
    {"id": "R016", "first": "Clara", "last": "Salazar", "email": "clara.salazar@example.com", "password": "Demo123!", "address": "#116 Purok 2 Santol Mataasnakhoy Batangas"},
    {"id": "R017", "first": "Joshua", "last": "Del Rosario", "email": "joshua.delrosario@example.com", "password": "Demo123!", "address": "#117 Purok 3 Santol Mataasnakhoy Batangas"},
    {"id": "R018", "first": "Bea", "last": "Cruz", "email": "bea.cruz@example.com", "password": "Demo123!", "address": "#118 Purok 4 Santol Mataasnakhoy Batangas"},
    {"id": "R019", "first": "Ryan", "last": "Navarro", "email": "ryan.navarro@example.com", "password": "Demo123!", "address": "#119 Purok 5 Santol Mataasnakhoy Batangas"},
    {"id": "R020", "first": "Mae", "last": "De Leon", "email": "mae.deleon@example.com", "password": "Demo123!", "address": "#120 Purok 6 Santol Mataasnakhoy Batangas"},
]

ADMIN = {"id": "A001", "first": "Geni", "last": "Santos", "email": "genisantos@example.com", "password": "G3n1P@ss", "contact": "9120000101", "address": "Municipal Hall", "role": "admin"}

REQUESTS = [
    {"code": "CR001", "resident_id": "R001", "type": "Clearance", "purpose": "Employment requirement", "request_dt": "2025-12-01 09:00", "status": "Released", "approved_by": "A001", "release_dt": "2025-12-02 10:00"},
    {"code": "CR002", "resident_id": "R005", "type": "Barangay Indigency", "purpose": "Medical assistance", "request_dt": "2025-12-02 11:00", "status": "Approved", "approved_by": "A001", "release_dt": None},
    {"code": "CR003", "resident_id": "R012", "type": "Clearance", "purpose": "Business permit", "request_dt": "2025-12-03 14:00", "status": "Pending", "approved_by": None, "release_dt": None},
    {"code": "CR004", "resident_id": "R018", "type": "Residency", "purpose": "School enrollment", "request_dt": "2025-12-04 16:00", "status": "Released", "approved_by": "A001", "release_dt": "2025-12-05 09:00"},
    {"code": "CR005", "resident_id": "R020", "type": "Good Moral Character", "purpose": "Job application", "request_dt": "2025-12-05 10:00", "status": "Approved", "approved_by": "A001", "release_dt": None},
]

REQUEST_LOGS = [
    {"code": "L001", "request_code": "CR001", "admin_id": "A001", "action": "Approved", "ts": "2025-12-01 12:00"},
    {"code": "L002", "request_code": "CR001", "admin_id": "A001", "action": "Released", "ts": "2025-12-02 10:00"},
    {"code": "L003", "request_code": "CR002", "admin_id": "A001", "action": "Approved", "ts": "2025-12-02 12:00"},
    {"code": "L004", "request_code": "CR004", "admin_id": "A001", "action": "Approved", "ts": "2025-12-04 18:00"},
    {"code": "L005", "request_code": "CR004", "admin_id": "A001", "action": "Released", "ts": "2025-12-05 09:00"},
]

PAYMENTS = [
    {"code": "P001", "request_code": "CR001", "amount": 0, "payment_dt": "2025-12-01 09:30", "method": "cash", "status": "Completed", "receipt": "REC-001", "handled_by": "A001", "remarks": "No fee required"},
    {"code": "P002", "request_code": "CR002", "amount": 0, "payment_dt": "2025-12-02 11:30", "method": "gcash", "status": "Completed", "receipt": "REC-002", "handled_by": "A001", "remarks": "No fee required"},
    {"code": "P003", "request_code": "CR004", "amount": 0, "payment_dt": "2025-12-04 16:30", "method": "cash", "status": "Completed", "receipt": "REC-003", "handled_by": "A001", "remarks": "No fee required"},
    {"code": "P004", "request_code": "CR005", "amount": 0, "payment_dt": "2025-12-05 10:30", "method": "bank", "status": "Pending", "receipt": None, "handled_by": "A001", "remarks": "Processing"},
]

STATUS_MAP = {
    "Pending": "pending",
    "Approved": "approved",
    "Released": "claimed",  # closest allowed state
}

PAYMENT_STATUS_MAP = {
    "Completed": "paid",
    "Pending": "pending",
}


def parse_dt(val: str | None):
    if not val:
        return None
    return dt.datetime.strptime(val, "%Y-%m-%d %H:%M")


def get_cert_type_id(cur, name: str) -> str:
    # Reuse ensure_certificate_type to avoid duplicates
    return ensure_certificate_type(name)


def seed():
    with app.app_context():
        # Ensure DB pool is ready
        initialize()
        conn = get_db()
        try:
            with conn.cursor() as cur:
                # Users: residents
                user_rows = [
                    (
                        r["id"],
                        f"{r['first']} {r['last']}",
                        r["email"],
                        generate_password_hash(r["password"]),
                        r.get("barangay", "Barangay Santol"),
                        r["address"],
                        "resident",
                    )
                    for r in RESIDENTS
                ]
                cur.executemany(
                    """
                    INSERT INTO users (id, fullName, email, password_hash, barangay, address, role)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE fullName=VALUES(fullName), email=VALUES(email), password_hash=VALUES(password_hash),
                        barangay=VALUES(barangay), address=VALUES(address), role=VALUES(role)
                    """,
                    user_rows,
                )

                # Admin user
                cur.execute(
                    """
                    INSERT INTO users (id, fullName, email, password_hash, barangay, address, role)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE fullName=VALUES(fullName), email=VALUES(email), password_hash=VALUES(password_hash),
                        barangay=VALUES(barangay), address=VALUES(address), role=VALUES(role)
                    """,
                    (
                        ADMIN["id"],
                        f"{ADMIN['first']} {ADMIN['last']}",
                        ADMIN["email"],
                        generate_password_hash(ADMIN["password"]),
                        "Barangay Santol",
                        ADMIN["address"],
                        "admin",
                    ),
                )

                conn.commit()
                print(f"✓ Inserted {len(RESIDENTS) + 1} users")

                # Certificate requests
                req_rows = []
                for req in REQUESTS:
                    req_id = int(req["code"][2:])  # CR001 -> 1
                    cert_type_id = get_cert_type_id(cur, req["type"])
                    status = STATUS_MAP.get(req["status"], "pending")
                    request_dt = parse_dt(req["request_dt"])
                    approved_at = request_dt if status in {"approved", "claimed", "ready_for_pickup"} else None
                    claimed_at = parse_dt(req["release_dt"]) if req.get("release_dt") and status == "claimed" else None
                    req_rows.append(
                        (
                            req_id,
                            req["resident_id"],
                            cert_type_id,
                            req["type"],
                            status,
                            req.get("purpose", "General purpose"),
                            "pickup",
                            request_dt,
                            request_dt,  # created_at
                            approved_at,
                            None,  # ready_at
                            claimed_at,
                        )
                    )

                cur.executemany(
                    """
                    INSERT INTO certificate_requests (id, user_id, certificate_type_id, type, status, purpose, claim_method, pickup_date_time, created_at, approved_at, ready_at, claimed_at)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE status=VALUES(status), purpose=VALUES(purpose), claim_method=VALUES(claim_method),
                        pickup_date_time=VALUES(pickup_date_time), approved_at=VALUES(approved_at), ready_at=VALUES(ready_at), claimed_at=VALUES(claimed_at)
                    """,
                    req_rows,
                )
                conn.commit()
                print(f"✓ Inserted {len(REQUESTS)} certificate requests")

                # Request logs
                log_rows = []
                for log in REQUEST_LOGS:
                    req_id = int(log["request_code"][2:])
                    ts = parse_dt(log["ts"])
                    log_rows.append((req_id, log["admin_id"], log["action"], ts))
                cur.executemany(
                    """
                    INSERT INTO request_logs (request_id, admin_id, action, timestamp)
                    VALUES (%s,%s,%s,%s)
                    """,
                    log_rows,
                )
                conn.commit()
                print(f"✓ Inserted {len(REQUEST_LOGS)} request logs")

                # Payments
                pay_rows = []
                for pay in PAYMENTS:
                    req_id = int(pay["request_code"][2:])
                    pay_dt = parse_dt(pay["payment_dt"])
                    pay_status = PAYMENT_STATUS_MAP.get(pay["status"], "pending")
                    pay_rows.append(
                        (
                            req_id,
                            pay["amount"],
                            pay["method"].lower(),
                            pay_status,
                            pay.get("receipt"),
                            pay.get("remarks"),
                            pay_dt,
                            pay.get("handled_by"),
                        )
                    )
                cur.executemany(
                    """
                    INSERT INTO payments (request_id, amount, payment_method, payment_status, receipt_number, remarks, payment_date, handled_by)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    pay_rows,
                )
                conn.commit()
                print(f"✓ Inserted {len(PAYMENTS)} payments")

            print("\n✓ All seed data inserted successfully!")

        except Exception as e:
            print(f"✗ Error seeding database: {e}")
            import traceback
            traceback.print_exc()
            conn.rollback()
            raise


if __name__ == "__main__":
    seed()
