-- Run as a MySQL or MariaDB administrator. Use a private copy.
-- Replace <PASSWORD> with a single-quoted password before running.
-- For a remote app, replace localhost in both account references with
-- the client PC's IP address as seen by the database server.
CREATE DATABASE IF NOT EXISTS licenses
    CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE licenses;

CREATE TABLE IF NOT EXISTS license_projects (
    name VARCHAR(180) PRIMARY KEY,
    next_id BIGINT NOT NULL DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

CREATE TABLE IF NOT EXISTS license_entries (
    project VARCHAR(180) NOT NULL,
    ID BIGINT NOT NULL,
    License TEXT NOT NULL,
    SerialNumber TEXT NOT NULL,
    DateTime VARCHAR(64) NOT NULL,
    Status VARCHAR(32) NOT NULL,
    PRIMARY KEY(project, ID),
    FOREIGN KEY(project) REFERENCES license_projects(name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin;

-- Run the following section once for a new application account.
-- If the account already exists, skip CREATE USER and use its current password.
CREATE USER 'license_app'@'localhost' IDENTIFIED BY <PASSWORD>;
GRANT CREATE, REFERENCES, SELECT, INSERT, UPDATE, DELETE
    ON licenses.* TO 'license_app'@'localhost';

SHOW TABLES;
