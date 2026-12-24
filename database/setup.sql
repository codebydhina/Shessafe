-- =========================================
-- SheSafe - Women Safety Analytics Platform
-- Upgraded MySQL Database Setup Script
-- =========================================

CREATE DATABASE IF NOT EXISTS safeher;
USE safeher;

-- Users table (for standard users & administrators)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL UNIQUE,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Incidents table (preserved & upgraded with coordinates, time, status, anonymity, evidence)
CREATE TABLE IF NOT EXISTS incidents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    name VARCHAR(100) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    location VARCHAR(150) NOT NULL,
    latitude DOUBLE NULL,
    longitude DOUBLE NULL,
    incident_type VARCHAR(50) NOT NULL,
    severity ENUM('Low', 'Medium', 'High') NOT NULL DEFAULT 'Medium',
    incident_date DATE NOT NULL,
    incident_time TIME NULL,
    description TEXT,
    is_anonymous TINYINT(1) NOT NULL DEFAULT 0,
    status ENUM('Pending', 'Verified', 'Rejected') NOT NULL DEFAULT 'Pending',
    evidence_filename VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Trusted emergency contacts (private per user)
CREATE TABLE IF NOT EXISTS emergency_contacts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    contact_name VARCHAR(100) NOT NULL,
    relationship VARCHAR(50) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(120) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- SOS emergency alerts log (private per user)
CREATE TABLE IF NOT EXISTS sos_alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    latitude DOUBLE NULL,
    longitude DOUBLE NULL,
    status ENUM('Pending', 'Active', 'Cancelled', 'Resolved') NOT NULL DEFAULT 'Pending',
    contacts_notified INT NOT NULL DEFAULT 0,
    notes VARCHAR(255) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- Sample incident data with coordinates and verification statuses
INSERT INTO incidents (name, phone, location, latitude, longitude, incident_type, severity, incident_date, incident_time, description, is_anonymous, status) VALUES
('Priya Sharma', '9876543210', 'MG Road, Bengaluru', 12.9756, 77.6066, 'Harassment', 'High', '2025-06-10', '20:30:00', 'Faced verbal harassment near the bus stop in the evening.', 0, 'Verified'),
('Anonymous', '9876543211', 'Andheri Station, Mumbai', 19.1197, 72.8464, 'Stalking', 'High', '2025-06-15', '21:15:00', 'Was followed by an unknown person from the station to the main road.', 1, 'Verified'),
('Kavya Reddy', '9876543212', 'Connaught Place, Delhi', 28.6315, 77.2167, 'Eve Teasing', 'Medium', '2025-06-18', '19:45:00', 'A group of men passed inappropriate comments while walking.', 0, 'Verified'),
('Anonymous', '9876543213', 'Koramangala, Bengaluru', 12.9352, 77.6245, 'Unsafe Area', 'Medium', '2025-06-20', '22:00:00', 'Street has no lighting at night, feels unsafe to walk alone.', 1, 'Pending'),
('Meera Iyer', '9876543214', 'Sector 18, Noida', 28.5708, 77.3261, 'Theft', 'High', '2025-06-22', '18:20:00', 'Bag was snatched near the metro station entrance.', 0, 'Verified'),
('Ananya Nair', '9876543215', 'Indiranagar 100ft Road, Bengaluru', 12.9784, 77.6408, 'Harassment', 'Medium', '2025-07-02', '20:10:00', 'Persistent catcalling near poorly lit side lane.', 0, 'Verified'),
('Anonymous', '9876543216', 'Bandra West, Mumbai', 19.0596, 72.8295, 'Unsafe Area', 'Low', '2025-07-05', '23:00:00', 'Broken streetlights along the pedestrian walkway.', 1, 'Pending'),
('Riya Kapoor', '9876543217', 'Hauz Khas, Delhi', 28.5494, 77.2001, 'Stalking', 'High', '2025-07-09', '21:40:00', 'Followed by a vehicle for two blocks.', 1, 'Verified');
