# eBarangayDocs - Certificate Request Management System

A Flask-based web application for managing barangay certificate requests, built with MySQL database backend.

## Features

- **User Management**: Resident and admin role-based authentication
- **Certificate Requests**: Create, track, and manage certificate requests
- **Payment Tracking**: Record and monitor payment status
- **Notifications**: Real-time notifications for request status updates
- **Audit Logs**: Complete audit trail for all system actions
- **Analytics Dashboard**: Admin dashboard with request and payment analytics

## Tech Stack

- **Backend**: Flask (Python)
- **Database**: MySQL 8.0+
- **Authentication**: Session-based with Werkzeug password hashing
- **Frontend**: HTML, CSS, JavaScript

## Project Structure

```
hey/
├── app.py                          # Main Flask application
├── static/
│   ├── app.js                      # Frontend JavaScript
│   └── style.css                   # Styles
├── templates/
│   ├── index.html                  # Landing page
│   ├── login.html                  # Resident login
│   ├── register.html               # User registration
│   ├── dashboard.html              # Resident dashboard
│   ├── admin_login.html            # Admin login
│   └── admin_dashboard.html        # Admin dashboard
└── scripts/
    ├── database_schema.sql         # Complete database schema
    └── seed_sample_data.py         # Sample data generator

```

## Database Schema

### Core Tables
- **users**: User accounts (residents and admins)
- **certificate_types**: Available certificate types and fees
- **certificate_requests**: Certificate requests with status tracking
- **notifications**: User notifications
- **audit_logs**: System audit trail
- **request_logs**: Request-specific action logs
- **payments**: Payment records
- **barangay_settings**: Barangay-specific configurations

### Key Features
- Soft deletes with `deleted_at` timestamps
- Full audit trail with user agent and session tracking
- Payment status tracking with foreign keys
- Indexed queries for optimal performance

## Installation

### Prerequisites
- Python 3.8+
- MySQL 8.0+
- pip

### Setup

1. **Clone the repository**
```bash
cd project\ adv/hey
```

2. **Create virtual environment**
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
```

3. **Install dependencies**
```bash
pip install -r ../requirements.txt
```

4. **Configure environment variables**
Create a `.env` file:
```env
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=ebarangay_docs
FLASK_SECRET_KEY=your-secret-key-here
FLASK_ENV=development
```

5. **Initialize database**
```bash
mysql -u root -p < scripts/database_schema.sql
```

6. **Run the application**
```bash
python app.py
```

The application will be available at `http://127.0.0.1:5000`

## Default Demo Accounts

### Resident Account
- Email: `demo@example.com`
- Password: `demo123`

### Admin Account
- Email: `admin@barangay.gov`
- Password: `admin123`

## API Endpoints

### Public Routes
- `GET /` - Landing page
- `POST /register` - User registration
- `POST /login` - User login
- `GET /logout` - User logout

### Resident Routes
- `GET /dashboard` - Resident dashboard
- `GET /api/dashboard` - Get dashboard data (JSON)
- `POST /api/requests` - Create certificate request
- `GET /api/requests/<id>/history` - Request history
- `POST /api/requests/<id>/payments` - Add payment

### Admin Routes
- `GET /admin/login` - Admin login page
- `GET /admin/dashboard` - Admin dashboard
- `PATCH /api/admin/requests/<id>` - Update request status
- `GET /api/admin/requests/<id>/history` - Request history
- `GET /api/admin/analytics/requests` - Request analytics
- `GET /api/admin/analytics/payments` - Payment analytics
- `GET /api/admin/analytics/overview` - Overview statistics
- `GET /api/admin/export/requests` - Export requests (CSV)

### Health Check
- `GET /health` - Database connectivity status

## Security Features

- Session-based authentication with secure cookies
- Password hashing with Werkzeug
- Input validation and sanitization
- SQL injection protection with parameterized queries
- XSS protection headers
- CSRF protection
- Audit logging for all critical actions

## Database Optimizations

- Indexed columns for fast lookups
- Connection pooling (15 connections)
- Retry logic for failed connections
- Soft deletes for data recovery
- Optimized queries with subqueries

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DB_HOST` | `localhost` | MySQL host |
| `DB_USER` | `root` | MySQL username |
| `DB_PASSWORD` | `` | MySQL password |
| `DB_NAME` | `ebarangay_docs` | Database name |
| `DB_AUTH_PLUGIN` | - | MySQL auth plugin (optional) |
| `FLASK_SECRET_KEY` | `dev-secret-key-change-me` | Flask secret key |
| `FLASK_ENV` | - | Environment (production/development) |
| `FLASK_DEBUG` | `False` | Enable debug mode |
| `PORT` | `5000` | Server port |

## Development

### Code Style
- Type hints for better IDE support
- Docstrings for all functions
- Consistent error handling
- Logging for debugging and monitoring

### Testing Health Endpoint
```bash
curl http://localhost:5000/health
```

### Viewing Logs
The application logs to stdout with INFO level by default.

## Production Deployment

1. Set environment variables:
```bash
export FLASK_ENV=production
export FLASK_SECRET_KEY=<strong-random-key>
export SESSION_COOKIE_SECURE=True
```

2. Use a production WSGI server:
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

3. Set up reverse proxy (nginx/Apache)

4. Enable HTTPS

5. Configure MySQL for production (proper user permissions, backups)

## License

MIT License

## Support

For issues and questions, please check the documentation or create an issue in the repository.
