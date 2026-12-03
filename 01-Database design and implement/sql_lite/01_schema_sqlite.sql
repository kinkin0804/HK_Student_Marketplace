-- =====================================================================
--  香港高校研究生二手交易平台
-- =====================================================================

PRAGMA foreign_keys = ON;

-- 可重复执行：按外键依赖的逆序先删旧表
DROP TABLE IF EXISTS favorite;
DROP TABLE IF EXISTS "transaction";
DROP TABLE IF EXISTS message;
DROP TABLE IF EXISTS item_image;
DROP TABLE IF EXISTS item;
DROP TABLE IF EXISTS "user";
DROP TABLE IF EXISTS category;
DROP TABLE IF EXISTS district;
DROP TABLE IF EXISTS university;

-- ---------------------------------------------------------------------
-- 1. 大学表（字典表）：香港高校列表
-- ---------------------------------------------------------------------
CREATE TABLE university (
    university_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    university_name TEXT NOT NULL UNIQUE,
    abbr            TEXT NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------
-- 2. 地区表（字典表）：香港 18 区
-- ---------------------------------------------------------------------
CREATE TABLE district (
    district_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    district_name TEXT NOT NULL UNIQUE,
    region        TEXT NOT NULL CHECK (region IN ('香港岛','九龙','新界'))
);

-- ---------------------------------------------------------------------
-- 3. 商品分类表（自关联，支持两级层级分类）
-- ---------------------------------------------------------------------
CREATE TABLE category (
    category_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL UNIQUE,
    parent_id     INTEGER REFERENCES category (category_id)
                      ON DELETE SET NULL ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- 4. 用户表（研究生）
-- ---------------------------------------------------------------------
CREATE TABLE "user" (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    nickname      TEXT,
    university_id INTEGER REFERENCES university (university_id)
                      ON DELETE SET NULL ON UPDATE CASCADE,
    district_id   INTEGER REFERENCES district (district_id)
                      ON DELETE SET NULL ON UPDATE CASCADE,
    role          TEXT NOT NULL DEFAULT 'student'
                      CHECK (role IN ('student','admin')),
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login_at TEXT
);

-- ---------------------------------------------------------------------
-- 5. 商品表（核心业务表）
-- ---------------------------------------------------------------------
CREATE TABLE item (
    item_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id      INTEGER NOT NULL REFERENCES "user" (user_id)
                       ON DELETE CASCADE ON UPDATE CASCADE,
    category_id    INTEGER NOT NULL REFERENCES category (category_id)
                       ON DELETE RESTRICT ON UPDATE CASCADE,
    title          TEXT NOT NULL,
    description    TEXT,
    price          DECIMAL(10,2) NOT NULL,
    original_price DECIMAL(10,2),
    item_condition TEXT NOT NULL DEFAULT '良好'
                       CHECK (item_condition IN ('全新','几乎全新','良好','一般','较差')),
    status         TEXT NOT NULL DEFAULT 'available'
                       CHECK (status IN ('available','reserved','sold','removed')),
    university_id  INTEGER REFERENCES university (university_id)
                       ON DELETE SET NULL ON UPDATE CASCADE,
    district_id    INTEGER REFERENCES district (district_id)
                       ON DELETE SET NULL ON UPDATE CASCADE,
    view_count     INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 模拟 MySQL 的 ON UPDATE CURRENT_TIMESTAMP：任何 UPDATE 都会刷新 updated_at
CREATE TRIGGER trg_item_updated_at
AFTER UPDATE ON item
FOR EACH ROW
BEGIN
    UPDATE item SET updated_at = CURRENT_TIMESTAMP WHERE item_id = OLD.item_id;
END;

-- ---------------------------------------------------------------------
-- 6. 商品图片表（一个商品可有多张图）
-- ---------------------------------------------------------------------
CREATE TABLE item_image (
    image_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL REFERENCES item (item_id)
                   ON DELETE CASCADE ON UPDATE CASCADE,
    image_url  TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

-- ---------------------------------------------------------------------
-- 7. 留言/询价表
-- ---------------------------------------------------------------------
CREATE TABLE message (
    message_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id     INTEGER NOT NULL REFERENCES item (item_id)
                    ON DELETE CASCADE ON UPDATE CASCADE,
    sender_id   INTEGER NOT NULL REFERENCES "user" (user_id)
                    ON DELETE CASCADE ON UPDATE CASCADE,
    receiver_id INTEGER NOT NULL REFERENCES "user" (user_id)
                    ON DELETE CASCADE ON UPDATE CASCADE,
    content     TEXT NOT NULL,
    is_read     INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0,1)),
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------------------------------------------------------------------
-- 8. 交易表（与商品 1:1 —— 一件商品最多对应一笔有效交易）
-- ---------------------------------------------------------------------
CREATE TABLE "transaction" (
    transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id        INTEGER NOT NULL UNIQUE REFERENCES item (item_id)
                       ON DELETE CASCADE ON UPDATE CASCADE,
    buyer_id       INTEGER NOT NULL REFERENCES "user" (user_id)
                       ON DELETE CASCADE ON UPDATE CASCADE,
    seller_id      INTEGER NOT NULL REFERENCES "user" (user_id)
                       ON DELETE CASCADE ON UPDATE CASCADE,
    agreed_price   DECIMAL(10,2) NOT NULL,
    status         TEXT NOT NULL DEFAULT 'pending'
                       CHECK (status IN ('pending','reserved','completed','cancelled')),
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at   TEXT
);

-- ---------------------------------------------------------------------
-- 9. 收藏表：用户-商品 M:N 关联表，复合主键天然防止重复收藏
-- ---------------------------------------------------------------------
CREATE TABLE favorite (
    user_id    INTEGER NOT NULL REFERENCES "user" (user_id)
                   ON DELETE CASCADE ON UPDATE CASCADE,
    item_id    INTEGER NOT NULL REFERENCES item (item_id)
                   ON DELETE CASCADE ON UPDATE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, item_id)
);

-- =====================================================================
-- 索引
-- =====================================================================
CREATE INDEX idx_category_parent         ON category (parent_id);
CREATE INDEX idx_user_university         ON "user" (university_id);
CREATE INDEX idx_user_district           ON "user" (district_id);
CREATE INDEX idx_item_seller             ON item (seller_id);
CREATE INDEX idx_item_category           ON item (category_id);
CREATE INDEX idx_item_status             ON item (status);
CREATE INDEX idx_item_district           ON item (district_id);
CREATE INDEX idx_item_university         ON item (university_id);
CREATE INDEX idx_item_price              ON item (price);
CREATE INDEX idx_item_category_district  ON item (category_id, district_id);
CREATE INDEX idx_item_image_item         ON item_image (item_id);
CREATE INDEX idx_message_item            ON message (item_id);
CREATE INDEX idx_message_sender          ON message (sender_id);
CREATE INDEX idx_message_receiver        ON message (receiver_id);
CREATE INDEX idx_message_created         ON message (created_at);
CREATE INDEX idx_transaction_buyer       ON "transaction" (buyer_id);
CREATE INDEX idx_transaction_seller      ON "transaction" (seller_id);
CREATE INDEX idx_transaction_status      ON "transaction" (status);
CREATE INDEX idx_favorite_item           ON favorite (item_id);


