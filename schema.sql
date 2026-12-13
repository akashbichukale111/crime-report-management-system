CREATE DATABASE IF NOT EXISTS crms CHARACTER SET utf8mb4;
USE crms;
CREATE TABLE IF NOT EXISTS users(
  id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(80) NOT NULL, email VARCHAR(120) UNIQUE NOT NULL,
  pw VARCHAR(255) NOT NULL, role ENUM('citizen','officer','admin') DEFAULT 'citizen',
  badge VARCHAR(20), station VARCHAR(100), rank_name VARCHAR(40),
  active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS complaints(
  id INT AUTO_INCREMENT PRIMARY KEY, cid VARCHAR(20) UNIQUE, citizen_id INT NOT NULL, assigned_to INT NULL,
  crime_type VARCHAR(40) NOT NULL, incident_at DATETIME NOT NULL, location VARCHAR(160) NOT NULL, city VARCHAR(60) NOT NULL,
  police_station VARCHAR(120),
  description TEXT NOT NULL, evidence VARCHAR(200),
  status ENUM('Submitted','Verified','Under Investigation','Action Taken','Closed','Rejected') DEFAULT 'Submitted',
  priority ENUM('normal','urgent') DEFAULT 'normal', created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(citizen_id) REFERENCES users(id), FOREIGN KEY(assigned_to) REFERENCES users(id) ON DELETE SET NULL);
CREATE TABLE IF NOT EXISTS updates(
  id INT AUTO_INCREMENT PRIMARY KEY, complaint_id INT NOT NULL, status VARCHAR(30), note VARCHAR(500), by_name VARCHAR(80),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(complaint_id) REFERENCES complaints(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS logs(
  id INT AUTO_INCREMENT PRIMARY KEY, actor VARCHAR(80), action VARCHAR(220), created_at DATETIME DEFAULT CURRENT_TIMESTAMP)
