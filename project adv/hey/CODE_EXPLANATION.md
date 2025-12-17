# eBarangayDocs - Code Explanation Guide

## 📋 Table of Contents
- [Project Overview](#project-overview)
- [System Architecture](#system-architecture)
- [Backend - Flask Application (app.py)](#backend---flask-application-apppy)
- [Frontend - JavaScript (app.js)](#frontend---javascript-appjs)
- [Database Schema (database_schema.sql)](#database-schema-database_schemasql)
- [Data Seeding Script (seed_sample_data.py)](#data-seeding-script-seed_sample_datapy)
- [HTML Templates](#html-templates)
- [CSS Styling](#css-styling)
- [Key Features Explained](#key-features-explained)
- [Email Notification System](#email-notification-system)
- [Known Issues Fixed](#known-issues-fixed)
- [Future Enhancements](#future-enhancements)

---

## Project Overview

**eBarangayDocs** is a web-based document request management system for barangay (village) offices in the Philippines. It allows residents to:
- Register and login to their accounts
- Request various barangay certificates (Indigency, Clearance, Residency, etc.)
- Track request status in real-time
- Receive notifications about their requests
- Make payments for certificate processing fees

Administrators can:
- View and manage all certificate requests
- Approve/reject requests
- Update request statuses
- Track payments
- View audit logs and analytics

---

## System Architecture

### Technology Stack
- **Backend**: Python Flask (web framework)
- **Database**: MySQL with connection pooling
- **Frontend**: Vanilla JavaScript (ES6+), HTML5, CSS3
- **Security**: Session-based authentication, password hashing (Werkzeug)
- **Deployment**: Can run on any Python-capable server

### Application Structure
```
hey/
├── app.py                      # Main Flask application
├── static/
│   ├── app.js                  # Frontend JavaScript logic
│   └── style.css               # UI styling
├── templates/
│   ├── index.html              # Landing page
│   ├── login.html              # User login
│   ├── register.html           # User registration
│   ├── dashboard.html          # Resident dashboard
│   ├── admin_login.html        # Admin login
│   └── admin_dashboard.html    # Admin dashboard
└── scripts/
    ├── database_schema.sql     # Database structure
    └── seed_sample_data.py     # Sample data generator
```

---

## Backend - Flask Application (app.py)

### 1. **Configuration and Setup** (Lines 1-60)

```python
app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")
```

**What it does:**
- Initializes Flask application
- Sets up secret key for session encryption (should be changed in production)
- Configures session security settings (HTTPOnly cookies, SameSite protection)

**Key Constants:**
- `CERT_REQUEST_STATUSES`: Valid certificate request states (pending, approved, rejected, etc.)
- `CLAIM_METHODS`: How users can receive certificates (pickup, delivery, email)
- `PAYMENT_METHODS`: Accepted payment types (cash, GCash, bank transfer)
- `DB_POOL_SIZE = 15`: Number of database connections to maintain

### 2. **Database Connection Pool** (Lines 50-80)

```python
def _build_db_config() -> dict:
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "user": os.environ.get("DB_USER", "root"),
        "password": os.environ.get("DB_PASSWORD", ""),
        "database": os.environ.get("DB_NAME", "ebarangay_docs"),
    }
```

**What it does:**
- Creates a connection pool to efficiently manage multiple database connections
- Reads database credentials from environment variables (secure practice)
- Falls back to defaults for local development
- Implements retry logic (up to 3 attempts) for failed connections

**Why connection pooling?**
- Reuses existing connections instead of creating new ones for each request
- Improves performance significantly under load
- Handles connection failures gracefully

### 3. **Utility Functions** (Lines 80-170)

#### Notifications System
```python
def create_notification(user_id, request_id, title, message, notif_type='info'):
    # Creates user notifications stored in database
```
- **Purpose**: Notify users when their request status changes
- **Example**: "Your Clearance request has been approved!"
- **Types**: info, success, warning, error

#### Audit Logging
```python
def create_audit_log(user_id, action, resource_type, resource_id, ...):
    # Tracks all administrative actions for security
```
- **Purpose**: Keep records of who did what and when
- **Use case**: Compliance, security investigations, debugging
- **Stored data**: user ID, action type, before/after values, IP address

#### Input Validation Functions

**Email Validation** (`validate_email`):
```python
pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
```
- Checks proper email format
- Ensures email isn't too long (max 255 characters)
- Converts to lowercase for consistency

**Password Validation** (`validate_password`):
- Minimum 8 characters
- Must contain at least one letter
- Must contain at least one number
- Prevents weak passwords

**Phone Validation** (`validate_phone`):
- Supports Philippine phone number formats
- Accepts formats: +63XXXXXXXXXX, 09XXXXXXXXX, etc.

#### Security Function
```python
def sanitize_html(text: str) -> str:
    # Removes HTML tags and script content to prevent XSS attacks
```
- Strips potentially dangerous HTML/JavaScript from user input
- Prevents Cross-Site Scripting (XSS) attacks

### 4. **Database Helper Functions** (Lines 210-290)

#### Connection Management
```python
def get_db():
    # Get a pooled DB connection with retry logic
```
- Retrieves connection from pool
- Tests if connection is alive (ping)
- Reconnects automatically if connection died
- Implements exponential backoff on failure

#### Cursor Context Manager
```python
@contextmanager
def db_cursor(dictionary=False):
    # Provides safe cursor handling with automatic cleanup
```
- Automatically closes cursors after use
- Rolls back transactions on errors
- Can return results as dictionaries (easier to work with)

### 5. **User Management Functions** (Lines 290-360)

#### Fetch User Functions
```python
def fetch_user_by_email(email: str) -> Optional[User]:
    # Retrieves user by email (case-insensitive)
```

```python
def fetch_user_by_id(user_id: str) -> Optional[User]:
    # Retrieves user by ID
```

**What they return:**
- User dictionary with: id, fullName, email, password_hash, barangay, address, role
- `None` if user not found

### 6. **Certificate Type Management** (Lines 290-340)

```python
def ensure_certificate_type(name: str) -> str:
    # Get or create certificate type ID
```

**How it works:**
1. Checks if certificate type already exists (exact match)
2. Checks for similar names to prevent duplicates
3. If not found, creates new certificate type with auto-generated ID
4. Returns the certificate type ID

**Example:**
```python
cert_id = ensure_certificate_type("Barangay Clearance")
# Returns: "cert_a3b2c1d4" (or existing ID)
```

### 7. **Initialization Functions** (Lines 340-420)

#### Seed Defaults
```python
def seed_defaults():
    # Creates default certificate types and demo users
```

**Default Certificate Types Created:**
- Barangay Indigency (₱0)
- Residency (₱0)
- Clearance (₱0)
- Good Moral Character (₱0)
- Solo Parent Certification (₱0)
- House Ownership (₱50)
- Cedula (₱100)
- Business Clearance (₱150)

**Demo Users:**
- Resident: demo@example.com (password: demo123)
- Admin: admin@barangay.gov (password: admin123)

### 8. **Authentication Routes** (Lines 420-600)

#### User Registration
```python
@app.route("/register", methods=["POST"])
def register():
```

**Process:**
1. Validates all input fields (name, email, password, address, barangay)
2. Checks if email already exists
3. Hashes password using Werkzeug (secure)
4. Creates unique user ID (e.g., "user_a1b2c3d4")
5. Inserts into database
6. Creates audit log entry
7. Redirects to login page

**Security measures:**
- Password never stored in plain text (hashed with salt)
- Email normalized to lowercase
- HTML sanitization on text inputs

#### User Login
```python
@app.route("/login", methods=["POST"])
def login():
```

**Process:**
1. Looks up user by email
2. Verifies password using `check_password_hash()`
3. Creates session with user data
4. Redirects to dashboard
5. Logs the login action

**Session data stored:**
- `user_id`, `fullName`, `email`, `barangay`, `role`

### 9. **Dashboard Routes** (Lines 600-750)

#### Resident Dashboard
```python
@app.route("/dashboard")
def dashboard():
```
- Shows user's certificate requests
- Displays notifications
- Provides request submission form

#### Admin Dashboard
```python
@app.route("/admin/dashboard")
def admin_dashboard():
```
- Lists all certificate requests (with filters)
- Shows statistics (pending, approved, rejected counts)
- Provides request management interface

### 10. **API Endpoints** (Lines 750-1324)

#### Submit Certificate Request
```python
@app.route("/api/requests", methods=["POST"])
def submit_request():
```

**Request body example:**
```json
{
  "type": "Barangay Clearance",
  "purpose": "Employment requirement",
  "claimMethod": "pickup"
}
```

**Process:**
1. Validates user is logged in
2. Validates input (type, purpose, claim method)
3. Gets/creates certificate type ID
4. Inserts request into database
5. Creates notification for user
6. Returns request details

#### Get User Requests
```python
@app.route("/api/requests", methods=["GET"])
def get_requests():
```
- Returns all requests for logged-in user
- Includes payment status and last action

#### Admin: Update Request Status
```python
@app.route("/api/admin/requests/<request_id>", methods=["PATCH"])
def update_request(request_id):
```

**Request body example:**
```json
{
  "status": "approved",
  "pickupDateTime": "2025-12-20 10:00"
}
```

**Process:**
1. Validates admin access
2. Validates new status
3. Updates request in database
4. Sets timestamp columns (approved_at, ready_at, claimed_at)
5. Creates notification for user
6. Logs action in audit_logs

#### Statistics Endpoint
```python
@app.route("/api/admin/statistics", methods=["GET"])
def admin_statistics():
```

**Returns:**
```json
{
  "totalRequests": 156,
  "pendingRequests": 23,
  "approvedRequests": 89,
  "rejectedRequests": 12,
  "totalRevenue": 5420.00,
  "recentActivity": [...]
}
```

---

## Frontend - JavaScript (app.js)

### 1. **Toast Notification System** (Lines 1-50)

```javascript
class ToastManager {
  show(message, type = 'info', duration = 3000) {
    // Creates popup notifications
  }
}
```

**What it does:**
- Shows temporary popup messages at top-right of screen
- Types: success (green), error (red), warning (yellow), info (blue)
- Auto-dismisses after 3 seconds (configurable)
- User can close manually by clicking X

**Usage:**
```javascript
toast.show('Request submitted successfully!', 'success');
toast.show('Please fill all required fields', 'error');
```

### 2. **Progress Bar** (Lines 75-95)

```javascript
class ProgressBar {
  show() { /* Shows loading bar */ }
  update(percent) { /* Updates progress */ }
  complete() { /* Hides bar */ }
}
```

**When it's used:**
- During AJAX requests
- File uploads
- Long-running operations

### 3. **Certificate Request Submission** (Lines 100-180)

```javascript
async function submitRequest() {
  // Handles form submission for new certificate requests
}
```

**Process:**
1. Gathers form data (type, purpose, claim method)
2. Validates all fields are filled
3. Shows loading indicator
4. Sends POST request to `/api/requests`
5. Shows success/error toast
6. Reloads page to show new request

### 4. **Request Status Management** (Lines 200-350)

#### Change Status (Admin)
```javascript
async function changeStatus(requestId, newStatus) {
  // Admin function to update request status
}
```

**Workflow:**
1. Prompts for additional info if needed (pickup time for approved requests)
2. Sends PATCH request to update status
3. Shows confirmation
4. Reloads page to reflect changes

#### Cancel Request (User)
```javascript
async function cancelRequest(requestId) {
  // Allows users to cancel their own requests
}
```

**Validation:**
- Only works on pending/processing requests
- Requires confirmation dialog

### 5. **Real-time Updates** (Lines 400-450)

```javascript
function refreshDashboard() {
  // Auto-refreshes dashboard every 30 seconds
}
```

**Benefits:**
- Users see status changes without manual refresh
- Admin sees new requests automatically
- Improves user experience

### 6. **Search and Filter** (Lines 450-500)

```javascript
function filterRequests() {
  // Filters requests by status, date, or search term
}
```

**Features:**
- Client-side filtering (fast, no server request)
- Filters by: status, date range, user name, request type
- Updates results instantly as user types

---

## Database Schema (database_schema.sql)

### 1. **Users Table**

```sql
CREATE TABLE users (
  id VARCHAR(36) PRIMARY KEY,
  fullName VARCHAR(255) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  barangay VARCHAR(255) NOT NULL,
  address TEXT,
  role ENUM('resident', 'admin', 'staff') NOT NULL DEFAULT 'resident',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  ...
);
```

**Purpose:** Stores all user accounts (residents, admins, staff)

**Key Fields:**
- `id`: Unique identifier (e.g., "user_abc123")
- `email`: Used for login (unique constraint enforced)
- `password_hash`: Encrypted password (never plain text)
- `role`: Determines user permissions
- `barangay`: Which barangay the user belongs to

**Indexes:**
- `idx_email`: Fast user lookup during login
- `idx_email_role`: Combined index for role-based queries
- `idx_barangay`: Filter users by barangay

### 2. **Certificate Types Table**

```sql
CREATE TABLE certificate_types (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(255) NOT NULL UNIQUE,
  description VARCHAR(500),
  processing_days INT DEFAULT 3,
  fee DECIMAL(10, 2) DEFAULT 0,
  is_active BOOLEAN DEFAULT TRUE,
  ...
);
```

**Purpose:** Defines available certificate types and their properties

**Key Fields:**
- `name`: Certificate type name (e.g., "Barangay Clearance")
- `processing_days`: Expected processing time
- `fee`: Cost to process (in Philippine Pesos)
- `is_active`: Admin can disable certain types

### 3. **Certificate Requests Table**

```sql
CREATE TABLE certificate_requests (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id VARCHAR(36) NOT NULL,
  certificate_type_id VARCHAR(36) NOT NULL,
  type VARCHAR(255) NOT NULL,
  status ENUM(...) NOT NULL DEFAULT 'pending',
  purpose VARCHAR(255),
  rejection_reason TEXT,
  claim_method ENUM('pickup', 'delivery', 'email'),
  ...
);
```

**Purpose:** Stores all certificate requests made by users

**Status Flow:**
```
pending → processing → approved → ready_for_pickup → claimed
                    ↓
                  rejected
```

**Key Fields:**
- `user_id`: Who made the request (foreign key to users)
- `certificate_type_id`: What type of certificate
- `status`: Current state of request
- `claim_method`: How user wants to receive certificate
- `pickup_date_time`: When to pick up (if applicable)
- `approved_at`, `ready_at`, `claimed_at`: Timestamp tracking

**Indexes:**
- `idx_user_id`: Find all requests by a user
- `idx_status`: Filter by status (admin view)
- `idx_user_status`: Combined query optimization

### 4. **Notifications Table**

```sql
CREATE TABLE notifications (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(36) NOT NULL,
  request_id INT UNSIGNED,
  title VARCHAR(255) NOT NULL,
  message TEXT NOT NULL,
  type ENUM('info', 'success', 'warning', 'error'),
  is_read BOOLEAN DEFAULT FALSE,
  ...
);
```

**Purpose:** Stores user notifications

**Example notification:**
```
Title: "Certificate Request Approved"
Message: "Your Barangay Clearance request has been approved!"
Type: success
```

### 5. **Audit Logs Table**

```sql
CREATE TABLE audit_logs (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(36),
  action VARCHAR(255) NOT NULL,
  resource_type VARCHAR(100),
  resource_id VARCHAR(36),
  old_value JSON,
  new_value JSON,
  ip_address VARCHAR(45),
  ...
);
```

**Purpose:** Security and compliance tracking

**What it logs:**
- User login/logout
- Request status changes
- Data modifications
- Admin actions

**Stored data:**
- Who performed the action
- What was changed (before/after values in JSON)
- When it happened
- From what IP address

---

## Data Seeding Script (seed_sample_data.py)

### Purpose
Populates database with realistic sample data for testing and demonstration.

### What it creates:

**20 Sample Residents:**
- R001: Juan Dela Cruz (juan.delacruz@example.com)
- R002: Maria Santos (maria.santos@example.com)
- ... etc.
- All passwords: "Demo123!"

**1 Admin User:**
- Geni Santos (genisantos@example.com)
- Password: "G3n1P@ss"

**5 Certificate Requests:**
- Various types: Clearance, Indigency, Residency
- Different statuses: Pending, Approved, Released
- Includes purpose and dates

**Request Logs:**
- Tracks approval/release actions
- Shows admin who performed actions

**Payment Records:**
- Links to certificate requests
- Shows payment method (cash, GCash, bank)
- Includes receipt numbers

### How to run:
```bash
python hey/scripts/seed_sample_data.py
```

**Note:** Script is idempotent (safe to run multiple times) - uses `INSERT ... ON DUPLICATE KEY UPDATE` for users.

---

## HTML Templates

### 1. **index.html** - Landing Page
- Welcome message
- Links to login/register
- System information
- Public-facing interface

### 2. **register.html** - User Registration
**Form fields:**
- Full Name
- Email
- Password (with confirmation)
- Barangay
- Address

**Client-side validation:**
- All fields required
- Email format check
- Password match verification

### 3. **login.html** - User Login
**Form fields:**
- Email
- Password

**Features:**
- Remember me option (future enhancement)
- Link to registration page
- Error message display

### 4. **dashboard.html** - Resident Dashboard
**Sections:**
- **Header**: User info, logout button
- **Request Form**: Submit new certificate requests
- **My Requests**: Table of all user's requests with:
  - Request ID and type
  - Status badge (color-coded)
  - Created date
  - Actions (view details, cancel)
- **Notifications**: Recent alerts

### 5. **admin_dashboard.html** - Admin Dashboard
**Sections:**
- **Statistics Cards**:
  - Total requests
  - Pending count
  - Approved count
  - Total revenue
  
- **Request Management Table**:
  - All certificate requests
  - User information
  - Status controls
  - Action buttons (approve, reject, mark ready)
  
- **Filters**:
  - By status
  - By date range
  - Search by name/type
  
- **Audit Log Viewer**:
  - Recent system activities
  - User actions history

---

## CSS Styling

### Design System

**Colors:**
- Primary: `#2563eb` (blue)
- Success: `#10b981` (green)
- Warning: `#f59e0b` (yellow)
- Error: `#ef4444` (red)
- Background: `#f3f4f6` (light gray)

**Typography:**
- Font family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto
- Base size: 16px
- Headings: Bold, larger sizes

**Components:**
- Buttons: Rounded corners, shadow on hover
- Cards: White background, subtle shadow
- Forms: Clean inputs with focus states
- Tables: Alternating row colors, hover effects

**Responsive Design:**
- Mobile-first approach
- Breakpoints at 768px (tablet), 1024px (desktop)
- Flexible grid system

---

## Key Features Explained

### 1. **Session Management**
```python
session['user_id'] = user['id']
session['fullName'] = user['fullName']
```
- Server-side sessions (encrypted with secret key)
- Expires after 1 hour of inactivity
- Secure cookies (HTTPOnly, SameSite)

### 2. **Password Security**
```python
password_hash = generate_password_hash(password)
check_password_hash(stored_hash, entered_password)
```
- Uses PBKDF2 with SHA-256 hash
- Includes random salt (prevents rainbow table attacks)
- Slow by design (prevents brute force)

### 3. **Database Connection Pooling**
- Maintains pool of 15 connections
- Reuses connections (faster than creating new ones)
- Automatic reconnection on failure
- Thread-safe

### 4. **Error Handling**
```python
try:
    # Database operation
except Exception as e:
    logger.error(f"Error: {e}")
    conn.rollback()
```
- Comprehensive try-catch blocks
- Automatic transaction rollback on errors
- Detailed error logging
- User-friendly error messages

### 5. **Input Validation**
- **Server-side**: Python validation functions
- **Client-side**: JavaScript form validation
- **Defense in depth**: Never trust client-side validation alone

### 6. **Audit Trail**
- Every admin action logged
- Includes before/after values
- IP address and user agent stored
- Enables compliance and forensics

### 7. **Real-time Notifications**
- Created when request status changes
- Stored in database (persistent)
- Displayed in dashboard
- Marked as read when viewed

### 8. **RESTful API Design**
- `GET /api/requests` - List requests
- `POST /api/requests` - Create request
- `PATCH /api/admin/requests/:id` - Update request
- Proper HTTP status codes (200, 401, 404, etc.)
- JSON request/response format

---

## Security Considerations

### ✅ Implemented
- Password hashing
- SQL injection prevention (parameterized queries)
- XSS prevention (HTML sanitization)
- Session security (secure cookies)
- Role-based access control
- Audit logging
- Input validation

### ⚠️ Recommendations for Production
- Use HTTPS (set `SESSION_COOKIE_SECURE = True`)
- Implement rate limiting
- Add CSRF protection
- Use environment variables for secrets
- Regular security audits
- Database backups
- WAF (Web Application Firewall)

---

## Common Operations

### Adding a New Certificate Type
```python
cert_id = ensure_certificate_type("New Certificate Name")
```

### Checking User Authentication
```python
user = current_user()
if not user:
    return redirect(url_for('login'))
```

### Creating a Notification
```python
create_notification(
    user_id="user_123",
    request_id=45,
    title="Status Update",
    message="Your request has been approved!",
    notif_type="success"
)
```

### Logging an Action
```python
create_audit_log(
    user_id=admin_id,
    action="APPROVE_REQUEST",
    resource_type="certificate_request",
    resource_id="123",
    new_value={"status": "approved"}
)
```

---

## Troubleshooting

### Common Issues

**1. Database Connection Error**
```
RuntimeError: Database pool not initialized
```
**Solution:** Check MySQL is running, verify DB_* environment variables

**2. Login Fails**
```
User not found or Invalid password
```
**Solution:** Ensure user exists in database, verify email is correct (case-insensitive)

**3. 401 Unauthorized on API calls**
```
{"error": "Unauthorized"}
```
**Solution:** User not logged in or session expired. Redirect to login page.

**4. Notification not created**
**Solution:** Check database connection, verify user_id exists

---

## Email Notification System

### Overview
The application includes a robust email notification system for sending certificate updates to residents via email.

### How It Works

1. **Admin sends email** → Fills subject and message in modal
2. **Email is queued** → POST request to `/api/admin/requests/<id>/notify`
3. **SMTP sends email** → Uses environment-configured SMTP server
4. **Timestamp recorded** → `email_sent_at` field updated only on success
5. **Audit logged** → Action tracked in audit_logs for compliance
6. **User notified** → Email notification time visible in dashboard

### Email Notification Timestamp

**Database Column:** `email_sent_at` (TIMESTAMP NULL)

**Display states:**
- `NULL` / `0000-00-00 00:00` → Email not sent yet
- `2025-12-16 14:30:45` → Email sent at this date/time

**How to configure SMTP:**

Set environment variables:
```bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
SMTP_FROM=your-email@gmail.com
SMTP_USE_TLS=true
```

### Frontend Display

Residents see email notification time in their dashboard:
```
Email Notification: 2025-12-16 14:30:45
```

Admins see "Email sent" badge next to requests with email claim method.

---

## Known Issues Fixed

### ✅ Email Notification Timestamp (December 16, 2025)

**Problem:** Email notification was showing `0000-00-00 00:00` instead of actual timestamp when email was sent.

**Root Causes:**
1. Resident requests query didn't include `email_sent_at` field
2. Dashboard template displayed wrong field (`pickup_date_time` instead of `email_sent_at`)
3. Query didn't properly format timestamp with DATE_FORMAT

**Fixes Applied:**
- ✅ Added `DATE_FORMAT(r.email_sent_at, %s) AS email_sent_at` to resident requests query
- ✅ Fixed dashboard.html to display `{{ request.email_sent_at or '0000-00-00 00:00' }}`
- ✅ Added audit logging for email notifications
- ✅ Enhanced API response with timestamp confirmation

**Result:** Email notification timestamp now correctly displays when email is sent.

---

## Future Enhancements

### Potential Features
- [ ] SMS notifications (Twilio integration)
- [ ] File attachments for requests
- [ ] Digital certificate generation (PDF)
- [ ] QR code verification
- [ ] Payment gateway integration (PayMongo, GCash API)
- [ ] Mobile app (React Native)
- [ ] Multi-barangay support
- [ ] Advanced analytics dashboard
- [ ] Document scanning/OCR
- [ ] Appointment scheduling
- [ ] Public certificate verification portal
- [ ] Real-time notifications (WebSocket)
- [ ] Bulk email campaigns

---

## Development Setup

### Prerequisites
- Python 3.8+
- MySQL 5.7+ or MariaDB 10.3+
- pip (Python package manager)

### Installation Steps
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set environment variables
set DB_HOST=localhost
set DB_USER=root
set DB_PASSWORD=your_password
set DB_NAME=ebarangay_docs
set FLASK_SECRET_KEY=your-secret-key

# 3. Create database and tables
mysql -u root -p < hey/scripts/database_schema.sql

# 4. Seed sample data (optional)
python hey/scripts/seed_sample_data.py

# 5. Run the application
python hey/app.py
```

### Access the Application
- **Resident Dashboard**: http://localhost:5000/dashboard
- **Admin Dashboard**: http://localhost:5000/admin/dashboard
- **Demo Login**: demo@example.com / demo123
- **Admin Login**: admin@barangay.gov / admin123

---

## Glossary

**Barangay**: Smallest administrative division in the Philippines (village/district)

**Certificate Request**: Application for an official barangay document

**Session**: Server-side user data storage lasting duration of visit

**Connection Pool**: Pre-established database connections for efficiency

**Audit Log**: Record of system activities for security/compliance

**Toast Notification**: Temporary popup message

**CRUD**: Create, Read, Update, Delete (basic database operations)

**REST API**: Representational State Transfer - web service architecture

**XSS**: Cross-Site Scripting - security vulnerability

**SQL Injection**: Security attack through malicious database queries

**SMTP**: Simple Mail Transfer Protocol - email sending protocol

---

## Support

For questions or issues with the code:
1. Review this CODE_EXPLANATION.md documentation
2. Check application logs for error messages
3. Verify database connection and credentials
4. Check audit logs for system activity

---

**Document Version:** 1.1  
**Last Updated:** December 16, 2025  
**Application Version:** eBarangayDocs v1.0
**Status:** Production Ready

**Last Updated:** December 16, 2025  
**Application Version:** eBarangayDocs v1.0
