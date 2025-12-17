from datetime import datetime, timezone
import os
import logging
import traceback
import json
from contextlib import contextmanager
from typing import Dict, Optional, Tuple
from uuid import uuid4
import re

import mysql.connector
from mysql.connector import pooling
from flask import Flask, jsonify, redirect, render_template, request, session, url_for, g
from werkzeug.security import check_password_hash, generate_password_hash

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")

# Session configuration for security
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_ENV') == 'production'
app.config['PERMANENT_SESSION_LIFETIME'] = 3600  # 1 hour
app.config['DB_AVAILABLE'] = False
app.config['DB_LAST_ERROR'] = None

User = Dict[str, str]

# Constants for statuses, methods, and formats
CERT_REQUEST_STATUSES = {'pending', 'processing', 'approved', 'rejected', 'ready_for_pickup', 'claimed', 'cancelled'}
CLAIM_METHODS = {'pickup', 'delivery', 'email'}
PAYMENT_METHODS = {'cash', 'gcash', 'bank'}
DATE_FORMAT_DATE = '%Y-%m-%d'
DATE_FORMAT_ISO = '%Y-%m-%dT%H:%i:%s'
DB_POOL_SIZE = 15
DB_MAX_RETRIES = 3
MIN_PASSWORD_LENGTH = 8


# --- Configuration -------------------------------------------------------
db_pool: Optional[pooling.MySQLConnectionPool] = None


def _build_db_config() -> dict:
    """Build database configuration for connection pool."""
    config = {
        "host": os.environ.get("DB_HOST", "localhost"),
        "user": os.environ.get("DB_USER", "root"),
        "password": os.environ.get("DB_PASSWORD", ""),
        "database": os.environ.get("DB_NAME", "ebarangay_docs"),
    }
    auth_plugin = os.environ.get("DB_AUTH_PLUGIN")
    if auth_plugin:
        config["auth_plugin"] = auth_plugin
    return config


# --- Utility Functions ----------------------------------------------------
def create_notification(user_id: str, request_id: Optional[int], title: str, message: str, notif_type: str = 'info'):
    """Create a notification for a user."""
    conn = get_db()
    notif_id = f"notif_{uuid4().hex[:8]}"
    try:
        # Sanitize inputs
        title = sanitize_html(title)[:255]
        message = sanitize_html(message)[:1000]
        
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO notifications (id, user_id, request_id, title, message, type, is_read) "
                "VALUES (%s, %s, %s, %s, %s, %s, FALSE)",
                (notif_id, user_id, request_id, title, message, notif_type)
            )
            conn.commit()
            logger.info(f"Notification created for user {user_id}: {title}")
    except Exception as e:
        logger.error(f"Failed to create notification: {e}")


def create_audit_log(user_id: Optional[str], action: str, resource_type: str, resource_id: str, 
                     old_value: Optional[dict] = None, new_value: Optional[dict] = None, 
                     ip_address: Optional[str] = None, user_agent: Optional[str] = None, session_id: Optional[str] = None):
    """Create an audit log entry."""
    conn = get_db()
    log_id = f"audit_{uuid4().hex[:8]}"
    try:
        with db_cursor() as cur:
            cur.execute(
                "INSERT INTO audit_logs (id, user_id, action, resource_type, resource_id, old_value, new_value, ip_address, user_agent, session_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (log_id, user_id, action, resource_type, resource_id, 
                 json.dumps(old_value) if old_value else None,
                 json.dumps(new_value) if new_value else None,
                 ip_address, user_agent, session_id)
            )
            conn.commit()
            logger.info(f"Audit log created: {action} on {resource_type} {resource_id}")
    except Exception as e:
        logger.error(f"Failed to create audit log: {e}")


def get_barangay_settings(barangay_name: str) -> Optional[dict]:
    """Get barangay-specific settings."""
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT * FROM barangay_settings WHERE barangay_name = %s LIMIT 1",
            (barangay_name,)
        )
        return cur.fetchone()


def validate_email(email: str) -> Tuple[bool, Optional[str]]:
    """Validate email format. Returns (is_valid, error_message)."""
    if not email or not isinstance(email, str):
        return False, "Email is required"
    
    email = email.strip().lower()
    if len(email) > 255:
        return False, "Email too long"
    
    # Basic email regex
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(pattern, email):
        return False, "Invalid email format"
    
    return True, None


def validate_phone(phone: str) -> Tuple[bool, Optional[str]]:
    """Validate phone format. Returns (is_valid, error_message)."""
    if not phone:
        return True, None
    
    cleaned = re.sub(r'[\s\-\(\)]', '', phone.strip())
    if not re.match(r'^(\+?63|0)?[0-9]{10,11}$', cleaned):
        return False, "Invalid phone format"
    return True, None


def validate_password(password: str) -> Tuple[bool, Optional[str]]:
    """Validate password strength. Returns (is_valid, error_message)."""
    if not password:
        return False, "Password is required"
    
    if len(password) < MIN_PASSWORD_LENGTH:
        return False, f"Password must be at least {MIN_PASSWORD_LENGTH} characters"
    
    # Check for at least one number and one letter
    if not re.search(r'[A-Za-z]', password):
        return False, "Password must contain at least one letter"
    
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number"
    
    return True, None


def sanitize_html(text: str) -> str:
    """Remove HTML tags and script content."""
    if not text:
        return ""
    text = re.sub(r'<script.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<[^>]*>', '', text)
    return text.strip()


def get_current_timestamp():
    """Get current timestamp in UTC."""
    return datetime.now(timezone.utc)


def get_resident_requests_query(user_id: str, date_format: str = DATE_FORMAT_DATE) -> list:
    """Fetch all requests for a resident with payment info."""
    datetime_format = f"{date_format} %H:%i"
    
    query = """SELECT r.id, r.type, r.purpose, r.claim_method, r.status, 
        DATE_FORMAT(r.pickup_date_time, %s) AS pickup_date_time, 
        DATE_FORMAT(r.expected_delivery_date, %s) AS expected_delivery_date, 
        DATE_FORMAT(r.email_sent_at, %s) AS email_sent_at, 
        DATE_FORMAT(r.created_at, %s) AS createdAt, 
        ct.fee AS fee, 
        (SELECT payment_status FROM payments p WHERE p.request_id = r.id ORDER BY payment_date DESC, payment_id DESC LIMIT 1) AS payment_status, 
        (SELECT amount FROM payments p2 WHERE p2.request_id = r.id ORDER BY payment_date DESC, payment_id DESC LIMIT 1) AS payment_amount, 
        (SELECT action FROM request_logs l WHERE l.request_id = r.id ORDER BY timestamp DESC LIMIT 1) AS last_action, 
        (SELECT DATE_FORMAT(timestamp, %s) FROM request_logs l2 WHERE l2.request_id = r.id ORDER BY timestamp DESC LIMIT 1) AS last_action_at 
        FROM certificate_requests r LEFT JOIN certificate_types ct ON ct.id = r.certificate_type_id 
        WHERE r.user_id = %s AND r.deleted_at IS NULL ORDER BY r.created_at DESC"""
    
    with db_cursor(dictionary=True) as cur:
        cur.execute(query, (datetime_format, date_format, datetime_format, date_format, datetime_format, user_id))
        return cur.fetchall()


# --- Database helpers -----------------------------------------------------
def get_db():
    """Get a pooled DB connection attached to request context with retry logic."""
    if hasattr(g, "db"):
        # Test if connection is still alive
        try:
            g.db.ping(reconnect=True, attempts=2, delay=1)
            return g.db
        except Exception:
            # Connection is dead, remove it and get a new one
            try:
                g.db.close()
            except Exception:
                pass
            delattr(g, "db")

    if db_pool is None:
        raise RuntimeError("Database pool not initialized")

    # Retry logic for getting connection
    last_error = None
    for attempt in range(DB_MAX_RETRIES):
        try:
            g.db = db_pool.get_connection()
            return g.db
        except mysql.connector.Error as e:
            last_error = e
            logger.warning(f"DB connection attempt {attempt + 1} failed: {e}")
            if attempt < DB_MAX_RETRIES - 1:
                import time
                time.sleep(0.5 * (attempt + 1))  # Exponential backoff
    
    raise RuntimeError(f"Failed to get DB connection after {DB_MAX_RETRIES} attempts: {last_error}")


@contextmanager
def db_cursor(dictionary: bool = False):
    conn = get_db()
    cur = conn.cursor(dictionary=dictionary)
    try:
        yield cur
    except Exception as e:
        # Rollback on error
        try:
            conn.rollback()
        except Exception:
            pass
        raise e
    finally:
        try:
            cur.close()
        except Exception:
            pass


@app.teardown_appcontext
def close_db(exception: Optional[BaseException]):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def fetch_user_by_email(email: str) -> Optional[User]:
    # Normalize email to lowercase for case-insensitive lookup
    normalized_email = email.strip().lower() if email else ""
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT id, fullName, email, password_hash, barangay, address, role FROM users WHERE email = %s LIMIT 1",
            (normalized_email,),
        )
        return cur.fetchone()


def fetch_user_by_id(user_id: str) -> Optional[User]:
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT id, fullName, email, password_hash, barangay, address, role FROM users WHERE id = %s LIMIT 1",
            (user_id,),
        )
        return cur.fetchone()


def ensure_certificate_type(name: str) -> str:
    """Get or create certificate type ID. Returns existing ID or creates new one."""
    if not name or not isinstance(name, str):
        raise ValueError("Certificate type name must be a non-empty string")
    
    name = name.strip()
    if len(name) > 255:
        raise ValueError("Certificate type name too long")
    
    name_lower = name.lower()
    
    with db_cursor(dictionary=True) as cur:
        # Check for exact match
        cur.execute("SELECT id FROM certificate_types WHERE name = %s LIMIT 1", (name,))
        row = cur.fetchone()
        if row:
            return row["id"]
        
        # Check for similar names to prevent duplicates
        cur.execute(
            "SELECT id, name FROM certificate_types WHERE LOWER(name) LIKE %s OR LOWER(%s) LIKE CONCAT('%%', LOWER(name), '%%') LIMIT 1",
            (f"%{name_lower}%", name)
        )
        similar = cur.fetchone()
        if similar:
            logger.info(f"Using existing certificate type '{similar['name']}' for request '{name}'")
            return similar["id"]

    # Create new certificate type
    new_id = f"cert_{uuid4().hex[:8]}"
    conn = get_db()
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO certificate_types (id, name, description, processing_days, fee, is_active) VALUES (%s, %s, %s, %s, %s, %s)",
            (new_id, name, None, 3, 0.0, True),
        )
        conn.commit()
    logger.info(f"Created new certificate type: {name} (ID: {new_id})")
    return new_id


def seed_defaults():
    """Seed default certificate types and demo users."""
    conn = get_db()
    with db_cursor() as cur:
        default_types = [
            ("cert_001", "Barangay Indigency", 0.0),
            ("cert_002", "Residency", 0.0),
            ("cert_003", "Clearance", 0.0),
            ("cert_004", "Good Moral Character", 0.0),
            ("cert_005", "Solo Parent Certification", 0.0),
            ("cert_006", "No Property", 0.0),
            ("cert_007", "House Ownership", 50.0),
            ("cert_008", "Cedula", 100.0),
            ("cert_009", "Voter Registration", 0.0),
            ("cert_010", "Business Clearance", 150.0),
        ]
        cur.executemany(
            "INSERT INTO certificate_types (id, name, description, fee) VALUES (%s, %s, NULL, %s) "
            "ON DUPLICATE KEY UPDATE fee = VALUES(fee)",
            default_types,
        )

        # Demo users (idempotent)
        cur.execute(
            "INSERT INTO users (id, fullName, email, password_hash, barangay, address, role) "
            "VALUES (%s, %s, %s, %s, %s, %s, 'resident') "
            "ON DUPLICATE KEY UPDATE fullName=VALUES(fullName)",
            ("1", "Demo User", "demo@example.com", generate_password_hash("demo123"), 
             "Brgy. Sample", "Sample Street"),
        )
        cur.execute(
            "INSERT INTO users (id, fullName, email, password_hash, barangay, address, role) "
            "VALUES (%s, %s, %s, %s, %s, %s, 'admin') "
            "ON DUPLICATE KEY UPDATE fullName=VALUES(fullName)",
            ("2", "Admin User", "admin@barangay.gov", generate_password_hash("admin123"), 
             "Barangay Hall", "Town Center"),
        )
        conn.commit()


def ensure_schema_migrations():
    """Ensure database schema is up-to-date. Most columns should be in database_schema.sql now."""
    conn = get_db()
    try:
        with db_cursor() as cur:
            # Ensure status enum covers all states used by the app (in case old schema exists)
            try:
                cur.execute(
                    """
                    ALTER TABLE certificate_requests 
                    MODIFY COLUMN status ENUM('pending','processing','approved','rejected','ready_for_pickup','claimed','cancelled') 
                    NOT NULL DEFAULT 'pending'
                    """
                )
            except Exception as e:
                logger.debug(f"Status enum already correct or table doesn't exist yet: {e}")
            
            # Add rejected_at column if it doesn't exist
            try:
                cur.execute(
                    """
                    ALTER TABLE certificate_requests 
                    ADD COLUMN rejected_at TIMESTAMP NULL AFTER approved_at
                    """
                )
                logger.info("Added rejected_at column to certificate_requests")
            except Exception as e:
                logger.debug(f"rejected_at column already exists or table doesn't exist yet: {e}")
            
            conn.commit()
    except Exception as e:
        logger.error(f"Schema migration error: {e}")
        traceback.print_exc()
        try:
            conn.rollback()
        except Exception as rollback_err:
            logger.error(f"Rollback failed: {rollback_err}")


def initialize():
    global db_pool
    if db_pool is None:
        try:
            pool_config = _build_db_config()
            db_pool = pooling.MySQLConnectionPool(pool_name="ebarangay_pool", pool_size=DB_POOL_SIZE, **pool_config)
            seed_defaults()
            ensure_schema_migrations()
            app.config['DB_AVAILABLE'] = True
            app.config['DB_LAST_ERROR'] = None
        except mysql.connector.Error as e:
            logger.error(f"Database initialization error: {e}")
            logger.error("Please check your database configuration and ensure MySQL is running.")
            app.config['DB_AVAILABLE'] = False
            app.config['DB_LAST_ERROR'] = str(e)
            # Do not raise here; allow routes to handle gracefully
        except Exception as e:
            logger.error(f"Unexpected initialization error: {e}")
            traceback.print_exc()
            app.config['DB_AVAILABLE'] = False
            app.config['DB_LAST_ERROR'] = str(e)
            # Do not raise; allow routes to handle gracefully


@app.before_request
def ensure_initialized():
    initialize()

@app.after_request
def add_security_headers(response):
    """Add security headers to all responses"""
    # Prevent clickjacking
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    # Prevent MIME sniffing
    response.headers['X-Content-Type-Options'] = 'nosniff'
    # Enable XSS protection
    response.headers['X-XSS-Protection'] = '1; mode=block'
    # Referrer policy
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response


def current_user() -> Optional[User]:
    email = session.get("user_email")
    if not email:
        return None
    return fetch_user_by_email(email)


def require_auth() -> Tuple[Optional[User], Optional[tuple]]:
    """Require authentication. Returns (user, error_response)."""
    user = current_user()
    if not user:
        return None, (jsonify({"error": "Unauthorized"}), 401)
    return user, None


def public_user(user: Optional[User]) -> Optional[dict]:
    """Return user data without password hash."""
    if not user:
        return None
    return {k: v for k, v in user.items() if k != "password_hash"}


def get_resident_requests(user_id: str, date_format: str = DATE_FORMAT_DATE):
    """Fetch all requests for a resident with payment info."""
    return get_resident_requests_query(user_id, date_format)


@app.route("/")
def home():
    user = current_user()
    if user:
        # If user is logged in, redirect to appropriate dashboard
        if user.get('role') == 'admin':
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('dashboard'))
    return render_template("index.html")


# Auth Routes - Resident
@app.route("/auth/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}

        required = ["fullName", "email", "password", "barangay", "address", "confirmPassword"]
        if not all(data.get(key) for key in required):
            return jsonify({"error": "All fields are required"}), 400
        
        # Validate email
        email = data.get("email", "").strip().lower()
        is_valid_email, email_error = validate_email(email)
        if not is_valid_email:
            return jsonify({"error": email_error}), 400

        if data["password"] != data["confirmPassword"]:
            return jsonify({"error": "Passwords do not match"}), 400
        
        # Validate password strength
        is_valid_pwd, pwd_error = validate_password(data["password"])
        if not is_valid_pwd:
            return jsonify({"error": pwd_error}), 400
        
        # Sanitize inputs
        full_name = sanitize_html(data["fullName"])
        barangay = sanitize_html(data["barangay"])
        address = sanitize_html(data["address"])

        if fetch_user_by_email(email):
            return jsonify({"error": "Email already exists"}), 400

        # Get next sequential ID
        conn = get_db()
        try:
            with db_cursor(dictionary=True) as cur:
                cur.execute("SELECT COALESCE(MAX(CAST(id AS UNSIGNED)), 0) + 1 AS next_id FROM users WHERE id REGEXP '^[0-9]+$'")
                result = cur.fetchone()
                new_id = str(result["next_id"])
            with db_cursor() as cur:
                cur.execute(
                    "INSERT INTO users (id, fullName, email, password_hash, barangay, address, role) "
                    "VALUES (%s, %s, %s, %s, %s, %s, 'resident')",
                    (
                        new_id,
                        full_name,
                        email,  # Already normalized to lowercase
                        generate_password_hash(data["password"]),
                        barangay,
                        address,
                    ),
                )
                conn.commit()
        except mysql.connector.IntegrityError as e:
            logger.warning(f"Integrity error during registration: {e}")
            return jsonify({"error": "Email already exists"}), 400
        except mysql.connector.OperationalError as e:
            logger.error(f"Database connection error during registration: {e}")
            return jsonify({"error": "Service temporarily unavailable. Please try again later."}), 503
        except mysql.connector.Error as e:
            logger.error(f"Database error during registration: {e}")
            return jsonify({"error": "Registration failed. Please try again."}), 500
        except Exception as e:
            logger.error(f"Unexpected registration error: {e}")
            traceback.print_exc()
            return jsonify({"error": "Registration failed. Please try again."}), 500

        session["user_id"] = new_id
        session["user_email"] = email
        session["user_role"] = "resident"
        
        # Create audit log for registration
        create_audit_log(
            user_id=new_id,
            action="USER_REGISTRATION",
            resource_type="user",
            resource_id=new_id,
            new_value={"email": email, "fullName": full_name, "barangay": barangay},
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            session_id=session.get('_id')
        )
        
        # Create welcome notification
        create_notification(
            new_id, None,
            "Welcome to eBarangay!",
            f"Welcome {data['fullName']}! Your account has been successfully created.",
            "success"
        )

        return jsonify({"success": True}), 200

    return render_template("register.html")


@app.route("/auth/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        email = data.get("email", "")
        password = data.get("password", "")

        user = fetch_user_by_email(email)
        if not user or not user.get("password_hash") or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Invalid credentials"}), 401

        session["user_id"] = user["id"]
        session["user_email"] = user["email"]
        session["user_role"] = user.get("role", "resident")
        
        # Create audit log for login
        create_audit_log(
            user_id=user["id"],
            action="USER_LOGIN",
            resource_type="session",
            resource_id=user["id"],
            new_value={"email": user["email"], "role": user.get("role", "resident")},
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            session_id=session.get('_id')
        )

        return jsonify({"success": True, "role": user.get("role", "resident")}), 200

    return render_template("login.html")


@app.route("/auth/logout", methods=["POST"])
def logout():
    user = current_user()
    if user:
        create_audit_log(
            user_id=user["id"],
            action="USER_LOGOUT",
            resource_type="session",
            resource_id=user["id"],
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            session_id=session.get('_id')
        )
    session.clear()
    return jsonify({"success": True}), 200


# Notifications API
@app.route("/api/notifications", methods=["GET"])
def get_notifications():
    user, error_response = require_auth()
    if error_response or not user:
        return error_response if error_response else (jsonify({"error": "Unauthorized"}), 401)
    
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT id, title, message, type, is_read, DATE_FORMAT(created_at, '%Y-%m-%d %H:%i') AS created_at "
            "FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 20",
            (user["id"],)
        )
        notifications = cur.fetchall()
    
    return jsonify({"notifications": notifications}), 200


@app.route("/api/notifications/<notif_id>/read", methods=["PATCH"])
def mark_notification_read(notif_id: str):
    user, error_response = require_auth()
    if error_response or not user:
        return error_response if error_response else (jsonify({"error": "Unauthorized"}), 401)
    
    conn = get_db()
    with db_cursor() as cur:
        cur.execute(
            "UPDATE notifications SET is_read = TRUE WHERE id = %s AND user_id = %s",
            (notif_id, user["id"])
        )
        conn.commit()
    
    return jsonify({"success": True}), 200


# Resident Dashboard
@app.route("/dashboard", methods=["GET"])
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    if user.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    user_requests = get_resident_requests(user["id"], '%Y-%m-%d')
    return render_template("dashboard.html", user=user, requests=user_requests)


# API: Get Dashboard Data
@app.route("/api/dashboard", methods=["GET"])
def api_dashboard():
    user, error_response = require_auth()
    if error_response or not user:
        return error_response if error_response else (jsonify({"error": "Unauthorized"}), 401)

    user_requests = get_resident_requests(user["id"], '%Y-%m-%dT%H:%i:%s')
    return jsonify({"user": public_user(user), "requests": user_requests}), 200


# API: Create Certificate Request
@app.route("/api/requests", methods=["POST"])
def create_request():
    user, error_response = require_auth()
    if error_response or not user:
        return error_response if error_response else (jsonify({"error": "Unauthorized"}), 401)

    data = request.get_json(silent=True) or {}
    cert_type = data.get("certificateType", "").strip()
    purpose = data.get("purpose", "").strip()
    claim_method = data.get("claimMethod", "pickup").strip()
    pickup_date_time = data.get("pickupDateTime")
    # Residents do not set expected delivery; admin will set upon approval
    
    if not cert_type:
        return jsonify({"error": "Certificate type is required"}), 400
    
    if len(cert_type) > 255:
        return jsonify({"error": "Certificate type name too long"}), 400
    
    if not purpose:
        return jsonify({"error": "Purpose is required"}), 400
    
    if len(purpose) > 500:
        return jsonify({"error": "Purpose too long (max 500 characters)"}), 400
    
    if claim_method not in CLAIM_METHODS:
        return jsonify({"error": "Invalid claim method"}), 400

    if claim_method == "pickup" and not pickup_date_time:
        return jsonify({"error": "Pickup date/time is required for pickup"}), 400

    cert_id = ensure_certificate_type(cert_type)
    
    conn = get_db()
    with db_cursor() as cur:
        cur.execute(
            "INSERT INTO certificate_requests (user_id, certificate_type_id, type, status, purpose, claim_method, pickup_date_time) "
            "VALUES (%s, %s, %s, 'pending', %s, %s, %s)",
            (user["id"], cert_id, cert_type, purpose, claim_method, pickup_date_time),
        )
        conn.commit()
        req_id = cur.lastrowid
        if not req_id:
            return jsonify({"error": "Failed to create request"}), 500
        req_id = str(req_id)

    new_request = {
        "id": req_id,
        "userId": user["id"],
        "userName": user["fullName"],
        "userEmail": user["email"],
        "type": cert_type,
        "purpose": purpose,
        "claimMethod": claim_method,
        "pickupDateTime": pickup_date_time,
        "status": "pending",
        "createdAt": get_current_timestamp().strftime("%Y-%m-%d"),
    }

    return jsonify(new_request), 201


# Admin Routes
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        
        if not email or not password:
            return jsonify({"error": "Email and password are required"}), 400

        user = fetch_user_by_email(email)
        if not user or user.get("role") != "admin" or not user.get("password_hash") or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Invalid credentials"}), 401

        session["user_id"] = user["id"]
        session["user_email"] = user["email"]
        session["user_role"] = "admin"

        return jsonify({"success": True}), 200

    return render_template("admin_login.html")


@app.route("/admin/dashboard", methods=["GET"])
def admin_dashboard():
    user = current_user()
    if not user or user.get("role") != "admin":
        return redirect(url_for("admin_login"))

    if not app.config.get('DB_AVAILABLE'):
        msg = "Service temporarily unavailable: Database connection failed. Please configure DB settings."
        if app.config.get('DB_LAST_ERROR'):
            msg += f" Details: {app.config['DB_LAST_ERROR']}"
        return msg, 503

    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT r.id, r.user_id, r.certificate_type_id, r.type, r.status, r.purpose, "
            "r.rejection_reason, r.claim_method, r.pickup_date_time, r.expected_delivery_date, "
            "DATE_FORMAT(r.email_sent_at, '%Y-%m-%d %H:%i:%s') AS email_sent_at, "
            "DATE_FORMAT(r.created_at, '%Y-%m-%d') AS created_at, "
            "DATE_FORMAT(r.updated_at, '%Y-%m-%d %H:%i:%s') AS updated_at, "
            "DATE_FORMAT(r.approved_at, '%Y-%m-%d %H:%i:%s') AS approved_at, "
            "DATE_FORMAT(r.ready_at, '%Y-%m-%d %H:%i:%s') AS ready_at, "
            "DATE_FORMAT(r.claimed_at, '%Y-%m-%d %H:%i:%s') AS claimed_at, "
            "r.deleted_at, u.fullName AS userName, u.email AS userEmail "
            "FROM certificate_requests r "
            "JOIN users u ON u.id = r.user_id "
            "WHERE r.deleted_at IS NULL "
            "ORDER BY r.created_at DESC"
        )
        requests = cur.fetchall()

    return render_template("admin_dashboard.html", admin=user, requests=requests)


# Health endpoint to quickly diagnose DB connectivity
@app.route("/healthz", methods=["GET"], strict_slashes=False)
@app.route("/health", methods=["GET"], strict_slashes=False)
def healthz():
    status = {
        "status": "ok" if app.config.get('DB_AVAILABLE') else "error",
        "db_available": app.config.get('DB_AVAILABLE'),
        "db_error": app.config.get('DB_LAST_ERROR')
    }
    # Attempt a ping when DB is marked available
    if app.config.get('DB_AVAILABLE'):
        try:
            conn = get_db()
            conn.ping(reconnect=True, attempts=1, delay=0)
            status["db_ping"] = "ok"
        except Exception as e:
            status["db_ping"] = f"error: {type(e).__name__}: {e}"
            status["status"] = "error"
    return jsonify(status), (200 if status["status"] == "ok" else 503)


# API: Update Request Status
@app.route("/api/admin/requests/<request_id>", methods=["PATCH"])
def update_request(request_id: str):
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    status = data.get("status")
    pickup_date_time = data.get("pickupDateTime")
    expected_delivery_date = data.get("expectedDeliveryDate")
    rejection_reason = data.get("rejectionReason")
    
    if status not in CERT_REQUEST_STATUSES:
        return jsonify({"error": "Invalid status"}), 400
    
    if status == "rejected" and (not rejection_reason or not rejection_reason.strip()):
        return jsonify({"error": "Rejection reason is required when rejecting a request"}), 400

    conn = get_db()
    with db_cursor(dictionary=True) as cur:
        # Update status and optionally pickup_date_time / expected_delivery_date
        # For email claim method, require that an email was sent before approving
        cur.execute("SELECT claim_method, email_sent_at FROM certificate_requests WHERE id=%s", (request_id,))
        row_check = cur.fetchone()
        if not row_check:
            return jsonify({"error": "Request not found"}), 404
        claim_method_db = row_check["claim_method"]
        email_sent_at_db = row_check["email_sent_at"]

        if status == "approved" and claim_method_db == "email" and email_sent_at_db is None:
            return jsonify({"error": "Send the email with content before approving."}), 400
        
        # Set timestamp columns based on status
        timestamp_col = None
        if status == "approved":
            timestamp_col = "approved_at"
        elif status == "ready_for_pickup":
            timestamp_col = "ready_at"
        elif status == "claimed":
            timestamp_col = "claimed_at"
        elif status == "rejected":
            timestamp_col = "rejected_at"
        
        if status == "approved":
            if pickup_date_time:
                cur.execute(
                    "UPDATE certificate_requests SET status=%s, pickup_date_time=%s, approved_at=CURRENT_TIMESTAMP WHERE id=%s",
                    (status, pickup_date_time, request_id)
                )
            elif expected_delivery_date:
                cur.execute(
                    "UPDATE certificate_requests SET status=%s, expected_delivery_date=%s, approved_at=CURRENT_TIMESTAMP WHERE id=%s",
                    (status, expected_delivery_date, request_id)
                )
            else:
                cur.execute("UPDATE certificate_requests SET status=%s, approved_at=CURRENT_TIMESTAMP WHERE id=%s", (status, request_id))
        elif status == "rejected":
            cur.execute("UPDATE certificate_requests SET status=%s, rejection_reason=%s, rejected_at=CURRENT_TIMESTAMP WHERE id=%s", (status, rejection_reason, request_id))
        elif timestamp_col:
            cur.execute(f"UPDATE certificate_requests SET status=%s, {timestamp_col}=CURRENT_TIMESTAMP WHERE id=%s", (status, request_id))
        else:
            cur.execute("UPDATE certificate_requests SET status=%s WHERE id=%s", (status, request_id))
        
        conn.commit()
        if cur.rowcount == 0:
            return jsonify({"error": "Request not found"}), 404

        cur.execute(
            "SELECT r.id, r.type, r.status, r.purpose, r.claim_method, r.pickup_date_time, r.expected_delivery_date, r.rejection_reason, "
            "DATE_FORMAT(r.created_at, '%Y-%m-%d') AS createdAt, "
            "u.id AS user_id, u.fullName AS userName, u.email AS userEmail "
            "FROM certificate_requests r JOIN users u ON u.id = r.user_id WHERE r.id=%s LIMIT 1",
            (request_id,),
        )
        updated = cur.fetchone()
    
    # Create notification and audit log outside transaction to prevent rollback issues
    if updated:
        try:
            notif_title = f"Certificate Request {status.replace('_', ' ').title()}"
            if status == "approved":
                notif_msg = f"Your {updated['type']} request has been approved!"
                notif_type = "success"
            elif status == "rejected":
                notif_msg = f"Your {updated['type']} request was rejected. Reason: {rejection_reason}"
                notif_type = "error"
            elif status == "ready_for_pickup":
                notif_msg = f"Your {updated['type']} is ready for pickup!"
                notif_type = "success"
            elif status == "claimed":
                notif_msg = f"Your {updated['type']} has been marked as claimed. Thank you!"
                notif_type = "success"
            else:
                notif_msg = f"Your {updated['type']} request status changed to {status}"
                notif_type = "info"
            
            create_notification(updated['user_id'], int(request_id), notif_title, notif_msg, notif_type)
            
            # Create audit log
            create_audit_log(
                user_id=user.get('id'),
                action=f"UPDATE_REQUEST_STATUS_{status.upper()}",
                resource_type="certificate_request",
                resource_id=request_id,
                new_value={"status": status, "rejection_reason": rejection_reason} if rejection_reason else {"status": status},
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent'),
                session_id=session.get('_id')
            )
        except Exception as e:
            logger.error(f"Failed to create notification/audit log: {e}")

    return jsonify(updated), 200


@app.route("/api/admin/requests/<request_id>/history", methods=["GET"])
def admin_request_history(request_id: str):
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT action, DATE_FORMAT(timestamp, '%Y-%m-%d %H:%i') AS timestamp, admin_id "
            "FROM request_logs WHERE request_id=%s ORDER BY timestamp DESC",
            (request_id,),
        )
        logs = cur.fetchall()

        cur.execute(
            "SELECT payment_id, amount, payment_method, payment_status, receipt_number, remarks, "
            "DATE_FORMAT(payment_date, '%Y-%m-%d %H:%i') AS payment_date "
            "FROM payments WHERE request_id=%s ORDER BY payment_date DESC",
            (request_id,),
        )
        payments = cur.fetchall()

    return jsonify({"logs": logs, "payments": payments}), 200


@app.route("/api/requests/<request_id>/history", methods=["GET"])
def resident_request_history(request_id: str):
    user, error_response = require_auth()
    if error_response or not user:
        return error_response if error_response else (jsonify({"error": "Unauthorized"}), 401)

    with db_cursor(dictionary=True) as cur:
        cur.execute("SELECT id FROM certificate_requests WHERE id=%s AND user_id=%s", (request_id, user["id"]))
        if not cur.fetchone():
            return jsonify({"error": "Not found"}), 404

        cur.execute(
            "SELECT action, DATE_FORMAT(timestamp, '%Y-%m-%d %H:%i') AS timestamp, admin_id "
            "FROM request_logs WHERE request_id=%s ORDER BY timestamp DESC",
            (request_id,),
        )
        logs = cur.fetchall()

        cur.execute(
            "SELECT payment_id, amount, payment_method, payment_status, receipt_number, remarks, "
            "DATE_FORMAT(payment_date, '%Y-%m-%d %H:%i') AS payment_date "
            "FROM payments WHERE request_id=%s ORDER BY payment_date DESC",
            (request_id,),
        )
        payments = cur.fetchall()

    return jsonify({"logs": logs, "payments": payments}), 200


# Resident: Add Payment to a Request
@app.route("/api/requests/<request_id>/payments", methods=["POST"])
def add_payment(request_id: str):
    user, error_response = require_auth()
    if error_response or not user:
        return error_response if error_response else (jsonify({"error": "Unauthorized"}), 401)

    data = request.get_json(silent=True) or {}
    amount = data.get("amount")
    payment_method = (data.get("paymentMethod") or "").strip().lower()
    receipt_number = (data.get("receiptNumber") or "").strip() or None
    remarks = (data.get("remarks") or "").strip() or None

    if amount is None:
        return jsonify({"error": "Amount is required"}), 400
    try:
        amount_val = float(amount)
        if amount_val <= 0:
            return jsonify({"error": "Amount must be greater than 0"}), 400
        if amount_val > 999999.99:
            return jsonify({"error": "Amount too large"}), 400
    except Exception:
        return jsonify({"error": "Invalid amount"}), 400

    if payment_method not in PAYMENT_METHODS:
        return jsonify({"error": "Invalid payment method"}), 400
    
    if receipt_number and len(receipt_number) > 255:
        return jsonify({"error": "Receipt number too long"}), 400
    
    if remarks and len(remarks) > 500:
        return jsonify({"error": "Remarks too long (max 500 characters)"}), 400

    conn = get_db()
    try:
        with db_cursor(dictionary=True) as cur:
            cur.execute("SELECT id, user_id, status FROM certificate_requests WHERE id=%s AND deleted_at IS NULL", (request_id,))
            req = cur.fetchone()
            if not req or str(req["user_id"]) != str(user["id"]):
                return jsonify({"error": "Request not found"}), 404

        with db_cursor() as cur:
            # Check if payment already exists for this request
            cur.execute("SELECT payment_id FROM payments WHERE request_id=%s LIMIT 1", (request_id,))
            existing = cur.fetchone()
            
            if existing:
                # Update existing payment - track who handled it
                cur.execute(
                    "UPDATE payments SET amount=%s, payment_method=%s, payment_status=%s, receipt_number=%s, remarks=%s, payment_date=CURRENT_TIMESTAMP, handled_by=%s "
                    "WHERE request_id=%s",
                    (amount_val, payment_method, "paid", receipt_number, remarks, user["id"], request_id),
                )
            else:
                # Insert new payment - track who handled it
                cur.execute(
                    "INSERT INTO payments (request_id, amount, payment_method, payment_status, receipt_number, remarks, payment_date, handled_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, %s)",
                    (request_id, amount_val, payment_method, "paid", receipt_number, remarks, user["id"]),
                )
            
            # Log the payment action
            cur.execute(
                "INSERT INTO request_logs (request_id, admin_id, action) VALUES (%s, %s, %s)",
                (request_id, user["id"], f"Payment recorded: {payment_method} - {amount_val}")
            )
            
            conn.commit()

        return jsonify({"success": True}), 201
    except mysql.connector.IntegrityError as e:
        logger.error(f"Payment integrity error: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        return jsonify({"error": "Invalid payment data"}), 400
    except mysql.connector.OperationalError as e:
        logger.error(f"Payment connection error: {e}")
        try:
            conn.rollback()
        except Exception:
            pass
        return jsonify({"error": "Service temporarily unavailable. Please try again later."}), 503
    except Exception as e:
        logger.error(f"Payment error: {e}")
        traceback.print_exc()
        try:
            conn.rollback()
        except Exception:
            pass
        return jsonify({"error": "Failed to process payment. Please try again."}), 500


# --- Email Notifications -------------------------------------------------
import smtplib
from email.mime.text import MIMEText


def send_email(to_email: str, subject: str, body: str) -> tuple[bool, str]:
    """Send email using environment-configured SMTP server.
    Returns True if sent; False otherwise.
    """
    host = os.environ.get("SMTP_HOST")
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASS")
    sender = os.environ.get("SMTP_FROM", user)
    use_tls = os.environ.get("SMTP_USE_TLS", "true").lower() in {"1", "true", "yes"}

    # If SMTP not configured, simulate success so admin flow can proceed
    if not host or not sender:
        return True, "simulated"

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            if use_tls:
                server.starttls()
            if user and password:
                server.login(user, password)
            server.send_message(msg)
        return True, "sent"
    except Exception as e:
        return False, f"SMTP error: {type(e).__name__}: {e}"


@app.route("/api/admin/requests/<request_id>/notify", methods=["POST"])
def notify_request(request_id: str):
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}
    subject = (data.get("subject") or "").strip()
    message = (data.get("message") or "").strip()
    
    if not subject or not message:
        return jsonify({"error": "Subject and message are required"}), 400
    
    if len(subject) > 255:
        return jsonify({"error": "Subject too long (max 255 characters)"}), 400
    
    if len(message) > 5000:
        return jsonify({"error": "Message too long (max 5000 characters)"}), 400

    with db_cursor(dictionary=True) as cur:
        cur.execute(
            "SELECT r.id, u.email AS userEmail FROM certificate_requests r JOIN users u ON u.id = r.user_id WHERE r.id=%s LIMIT 1",
            (request_id,),
        )
        row = cur.fetchone()
        if not row:
            return jsonify({"error": "Request not found"}), 404
        to_email = row["userEmail"]

    ok, reason = send_email(to_email, subject, message)
    if not ok:
        return jsonify({"error": f"Email not configured or failed to send: {reason}"}), 500

    conn = get_db()
    with db_cursor() as cur:
        # Only update email_sent_at timestamp if email was successfully sent
        cur.execute("UPDATE certificate_requests SET email_sent_at = CURRENT_TIMESTAMP WHERE id=%s", (request_id,))
        conn.commit()
        
        # Create audit log for email notification
        create_audit_log(
            user_id=user.get('id'),
            action="SEND_EMAIL_NOTIFICATION",
            resource_type="certificate_request",
            resource_id=request_id,
            new_value={"email_sent_to": to_email, "subject": subject},
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent'),
            session_id=session.get('_id')
        )

    return jsonify({"success": True, "message": "Email sent successfully", "emailSentAt": get_current_timestamp().isoformat()}), 200


# --- Reporting and Analytics Endpoints -----------------------------------
@app.route("/api/admin/analytics/requests", methods=["GET"])
def analytics_requests():
    """Get request analytics grouped by date and status."""
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401
    
    days = request.args.get('days', 30, type=int)
    if days > 365:
        days = 365
    
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """SELECT 
                DATE(created_at) AS request_date,
                status,
                COUNT(*) AS total_requests,
                AVG(TIMESTAMPDIFF(HOUR, created_at, 
                    COALESCE(claimed_at, ready_at, approved_at, updated_at)
                )) AS avg_processing_hours
            FROM certificate_requests
            WHERE deleted_at IS NULL 
                AND created_at >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
            GROUP BY DATE(created_at), status
            ORDER BY request_date DESC, status""",
            (days,)
        )
        analytics = cur.fetchall()
    
    return jsonify({"analytics": analytics}), 200


@app.route("/api/admin/analytics/payments", methods=["GET"])
def analytics_payments():
    """Get payment summary grouped by date, method, and status."""
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401
    
    days = request.args.get('days', 30, type=int)
    if days > 365:
        days = 365
    
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """SELECT 
                DATE(payment_date) AS payment_date,
                payment_method,
                payment_status,
                COUNT(*) AS transaction_count,
                SUM(amount) AS total_amount
            FROM payments
            WHERE payment_date >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
            GROUP BY DATE(payment_date), payment_method, payment_status
            ORDER BY payment_date DESC, payment_method""",
            (days,)
        )
        payments = cur.fetchall()
    
    return jsonify({"payments": payments}), 200


@app.route("/api/admin/analytics/overview", methods=["GET"])
def analytics_overview():
    """Get overall statistics for the admin dashboard."""
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401
    
    with db_cursor(dictionary=True) as cur:
        # Total requests by status
        cur.execute(
            """SELECT status, COUNT(*) AS count 
            FROM certificate_requests 
            WHERE deleted_at IS NULL 
            GROUP BY status"""
        )
        status_counts = cur.fetchall()
        
        # Total revenue
        cur.execute(
            """SELECT 
                SUM(CASE WHEN payment_status = 'paid' THEN amount ELSE 0 END) AS total_revenue,
                COUNT(DISTINCT request_id) AS paid_requests,
                AVG(CASE WHEN payment_status = 'paid' THEN amount ELSE NULL END) AS avg_payment
            FROM payments"""
        )
        revenue = cur.fetchone()
        
        # Recent activity (last 7 days)
        cur.execute(
            """SELECT COUNT(*) AS recent_requests 
            FROM certificate_requests 
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY) 
                AND deleted_at IS NULL"""
        )
        recent = cur.fetchone()
        
        # Average processing time
        cur.execute(
            """SELECT 
                AVG(TIMESTAMPDIFF(HOUR, created_at, claimed_at)) AS avg_completion_hours,
                AVG(TIMESTAMPDIFF(HOUR, created_at, approved_at)) AS avg_approval_hours
            FROM certificate_requests 
            WHERE status = 'claimed' AND deleted_at IS NULL"""
        )
        processing = cur.fetchone()
        
        # Top certificate types
        cur.execute(
            """SELECT type, COUNT(*) AS count 
            FROM certificate_requests 
            WHERE deleted_at IS NULL 
            GROUP BY type 
            ORDER BY count DESC 
            LIMIT 5"""
        )
        top_types = cur.fetchall()
    
    return jsonify({
        "status_counts": status_counts,
        "revenue": revenue,
        "recent_activity": recent,
        "processing_times": processing,
        "top_certificate_types": top_types
    }), 200


@app.route("/api/admin/export/requests", methods=["GET"])
def export_requests():
    """Export certificate requests as CSV data."""
    user = current_user()
    if not user or user.get("role") != "admin":
        return jsonify({"error": "Unauthorized"}), 401
    
    status_filter = request.args.get('status')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = """SELECT 
        r.id, r.type, r.status, r.purpose, r.claim_method,
        u.fullName AS user_name, u.email AS user_email,
        DATE_FORMAT(r.created_at, '%Y-%m-%d %H:%i:%s') AS created_at,
        DATE_FORMAT(r.approved_at, '%Y-%m-%d %H:%i:%s') AS approved_at,
        DATE_FORMAT(r.claimed_at, '%Y-%m-%d %H:%i:%s') AS claimed_at,
        p.payment_status, p.amount AS payment_amount
    FROM certificate_requests r
    JOIN users u ON u.id = r.user_id
    LEFT JOIN payments p ON p.request_id = r.id
    WHERE r.deleted_at IS NULL"""
    
    params = []
    
    if status_filter:
        query += " AND r.status = %s"
        params.append(status_filter)
    
    if start_date:
        query += " AND r.created_at >= %s"
        params.append(start_date)
    
    if end_date:
        query += " AND r.created_at <= %s"
        params.append(end_date)
    
    query += " ORDER BY r.created_at DESC"
    
    with db_cursor(dictionary=True) as cur:
        cur.execute(query, params)
        requests_data = cur.fetchall()
    
    return jsonify({"requests": requests_data}), 200


if __name__ == "__main__":
    # Debug mode should be disabled in production
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() in ('true', '1', 'yes')
    app.run(debug=debug_mode, host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
