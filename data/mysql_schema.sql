-- Optional: MySQL setup (SQLite is used by default and needs no setup).
-- Then set DB_URL=mysql+pymysql://medicine_user:change_me@localhost:3306/medicine_db in .env
-- and run:  python -m src.ingest
CREATE DATABASE IF NOT EXISTS medicine_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
-- CREATE USER 'medicine_user'@'localhost' IDENTIFIED BY 'change_me';
-- GRANT ALL PRIVILEGES ON medicine_db.* TO 'medicine_user'@'localhost';

USE medicine_db;

-- src/ingest.py (re)creates this table automatically; shown here for reference.
CREATE TABLE IF NOT EXISTS medicines (
    record_id VARCHAR(20)  NOT NULL PRIMARY KEY,
    brand     VARCHAR(120) NOT NULL,
    generic   VARCHAR(200) NOT NULL,
    strength  VARCHAR(60)  NOT NULL,
    form      VARCHAR(60)  NOT NULL,
    company   VARCHAR(160) NOT NULL,
    INDEX idx_generic (generic),
    INDEX idx_brand (brand),
    INDEX idx_company (company)
);
