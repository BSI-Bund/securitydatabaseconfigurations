-- Run as an administrator on a new installation. Existing accounts keep
-- their credentials. Keep the generated passwords private and replace them before unlock.
CREATE DATABASE IF NOT EXISTS appdb CHARACTER SET utf8mb4;
CREATE USER IF NOT EXISTS 'app_admin'@'127.0.0.1' IDENTIFIED BY RANDOM PASSWORD REQUIRE SSL ACCOUNT LOCK;
CREATE USER IF NOT EXISTS 'app_reader'@'127.0.0.1' IDENTIFIED BY RANDOM PASSWORD REQUIRE SSL ACCOUNT LOCK;
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX ON appdb.* TO 'app_admin'@'127.0.0.1';
GRANT SELECT ON appdb.* TO 'app_reader'@'127.0.0.1';
