-- =============================================
-- MariaDB initialization script
-- File: init_users.sql
-- Purpose: initial setup of users and base database
-- =============================================

-- Connect to system database "mysql"
USE mysql;

-- Create application database
CREATE DATABASE IF NOT EXISTS appdb
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_general_ci;

-- Create admin user for the application
CREATE USER IF NOT EXISTS 'app_admin'@'localhost' ACCOUNT LOCK;
GRANT ALL PRIVILEGES ON appdb.* TO 'app_admin'@'localhost';

-- Optional: read-only user (e.g., for reports)
CREATE USER IF NOT EXISTS 'app_reader'@'localhost' ACCOUNT LOCK;
GRANT SELECT ON appdb.* TO 'app_reader'@'localhost';

-- Apply privileges
FLUSH PRIVILEGES;

-- Success message
SELECT 'MariaDB initialization completed.' AS status;
