-- eBarangayDocs Database Schema
-- MySQL database for managing barangay certificate requests

CREATE DATABASE IF NOT EXISTS ebarangay_docs;
USE ebarangay_docs;

-- Users table (stores resident and admin accounts)
CREATE TABLE IF NOT EXISTS users (
  id VARCHAR(36) PRIMARY KEY,
  fullName VARCHAR(255) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  barangay VARCHAR(255) NOT NULL,
  address TEXT,
  role ENUM('resident', 'admin', 'staff') NOT NULL DEFAULT 'resident',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  deleted_at TIMESTAMP NULL,
  INDEX idx_email (email),
  INDEX idx_email_role (email, role),
  INDEX idx_barangay (barangay),
  INDEX idx_role (role)
);

-- Certificate Types table (stores available certificate types)
CREATE TABLE IF NOT EXISTS certificate_types (
  id VARCHAR(36) PRIMARY KEY,
  name VARCHAR(255) NOT NULL UNIQUE,
  description VARCHAR(500),
  processing_days INT DEFAULT 3,
  fee DECIMAL(10, 2) DEFAULT 0,
  is_active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_is_active (is_active)
);

-- Certificate Requests table (stores user requests for certificates)
CREATE TABLE IF NOT EXISTS certificate_requests (
  id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id VARCHAR(36) NOT NULL,
  certificate_type_id VARCHAR(36) NOT NULL,
  type VARCHAR(255) NOT NULL,
  status ENUM('pending', 'processing', 'approved', 'rejected', 'ready_for_pickup', 'claimed', 'cancelled') NOT NULL DEFAULT 'pending',
  purpose VARCHAR(255),
  rejection_reason TEXT,
  claim_method ENUM('pickup', 'delivery', 'email') NOT NULL DEFAULT 'pickup',
  pickup_date_time DATETIME NULL,
  expected_delivery_date DATETIME NULL,
  email_sent_at TIMESTAMP NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  approved_at TIMESTAMP NULL,
  rejected_at TIMESTAMP NULL,
  ready_at TIMESTAMP NULL,
  claimed_at TIMESTAMP NULL,
  deleted_at TIMESTAMP NULL,
  PRIMARY KEY (id),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (certificate_type_id) REFERENCES certificate_types(id) ON DELETE RESTRICT,
  INDEX idx_user_id (user_id),
  INDEX idx_status (status),
  INDEX idx_created_at (created_at),
  INDEX idx_user_status (user_id, status),
  INDEX idx_status_created (status, created_at)
);

-- Notifications table (stores user notifications)
CREATE TABLE IF NOT EXISTS notifications (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(36) NOT NULL,
  request_id INT UNSIGNED,
  title VARCHAR(255) NOT NULL,
  message TEXT NOT NULL,
  type ENUM('info', 'success', 'warning', 'error') NOT NULL DEFAULT 'info',
  is_read BOOLEAN DEFAULT FALSE,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (request_id) REFERENCES certificate_requests(id) ON DELETE SET NULL,
  INDEX idx_user_id (user_id),
  INDEX idx_is_read (is_read),
  INDEX idx_created_at (created_at)
);

-- Audit Log table (stores system activity for security)
CREATE TABLE IF NOT EXISTS audit_logs (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(36),
  action VARCHAR(255) NOT NULL,
  resource_type VARCHAR(100),
  resource_id VARCHAR(36),
  old_value JSON,
  new_value JSON,
  ip_address VARCHAR(45),
  user_agent TEXT,
  session_id VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_user_id (user_id),
  INDEX idx_action (action),
  INDEX idx_created_at (created_at),
  INDEX idx_action_created (action, created_at)
);

-- Request Logs table (tracks actions per request)
CREATE TABLE IF NOT EXISTS request_logs (
  log_id INT AUTO_INCREMENT PRIMARY KEY,
  request_id INT UNSIGNED NOT NULL,
  admin_id VARCHAR(36),
  action VARCHAR(255) NOT NULL,
  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (request_id) REFERENCES certificate_requests(id) ON DELETE CASCADE,
  FOREIGN KEY (admin_id) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_request (request_id),
  INDEX idx_action_ts (action, timestamp)
);

-- Payments table (tracks payments per request)
CREATE TABLE IF NOT EXISTS payments (
  payment_id INT AUTO_INCREMENT PRIMARY KEY,
  request_id INT UNSIGNED NOT NULL,
  amount DECIMAL(10,2) NOT NULL,
  payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  payment_method VARCHAR(50) NOT NULL,
  payment_status ENUM('pending', 'paid') DEFAULT 'pending',
  receipt_number VARCHAR(255),
  handled_by VARCHAR(36),
  remarks TEXT,
  FOREIGN KEY (request_id) REFERENCES certificate_requests(id) ON DELETE CASCADE,
  FOREIGN KEY (handled_by) REFERENCES users(id) ON DELETE SET NULL,
  INDEX idx_request_status (request_id, payment_status),
  INDEX idx_method (payment_method),
  INDEX idx_payment_status_date (payment_status, payment_date)
);

-- Barangay Settings table (stores barangay-specific configurations)
CREATE TABLE IF NOT EXISTS barangay_settings (
  id VARCHAR(36) PRIMARY KEY,
  barangay_name VARCHAR(255) NOT NULL UNIQUE,
  contact_email VARCHAR(255),
  phone VARCHAR(20),
  address TEXT,
  office_hours VARCHAR(255),
  max_requests_per_day INT DEFAULT 10,
  default_processing_days INT DEFAULT 3,
  logo_url VARCHAR(255),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_barangay_name (barangay_name)
);

-- Create index for faster unread notification queries
CREATE INDEX IF NOT EXISTS idx_user_read ON notifications(user_id, is_read);

-- Insert default certificate types
INSERT INTO certificate_types (id, name, description, processing_days, fee) VALUES
('cert_001', 'Barangay Indigency', 'Certificate for indigent individuals', 1, 0.00),
('cert_002', 'Residency', 'Certificate proving residency in the barangay', 2, 0.00),
('cert_003', 'Clearance', 'Official clearance certificate from the barangay', 1, 0.00),
('cert_004', 'Good Moral Character', 'Certificate of good moral character', 2, 0.00),
('cert_005', 'Solo Parent Certification', 'Certification for solo parents', 2, 0.00),
('cert_006', 'No Property', 'Certificate stating no property ownership', 2, 0.00),
('cert_007', 'House Ownership', 'Certificate of house ownership', 3, 50.00),
('cert_008', 'Cedula', 'Community Tax Certificate', 1, 100.00),
('cert_009', 'Voter Registration', 'Voter registration certificate', 2, 0.00),
('cert_010', 'Business Clearance', 'Annual business clearance renewal', 3, 150.00)
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;

-- Create sample barangay
INSERT INTO barangay_settings (id, barangay_name, contact_email, phone, address, office_hours) VALUES
('bg_001', 'Brgy. Demo', 'admin@barangay.gov', '+63-2-123-4567', 'Sample Street, Demo City', 'Mon-Fri 8:00 AM - 5:00 PM')
ON DUPLICATE KEY UPDATE updated_at = CURRENT_TIMESTAMP;
