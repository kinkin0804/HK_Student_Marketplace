-- =====================================================================
--  香港高校研究生二手交易平台
-- =====================================================================

DROP DATABASE IF EXISTS hk_secondhand;
CREATE DATABASE hk_secondhand
    DEFAULT CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
USE hk_secondhand;

-- ---------------------------------------------------------------------
-- 1. 大学表（字典表）：香港高校列表
-- ---------------------------------------------------------------------
CREATE TABLE university (
    university_id   INT          NOT NULL AUTO_INCREMENT COMMENT '大学ID，主键',
    university_name VARCHAR(100) NOT NULL                COMMENT '大学全称',
    abbr            VARCHAR(20)  NOT NULL                COMMENT '英文缩写，如 HKU',
    PRIMARY KEY (university_id),
    UNIQUE KEY uk_university_name (university_name),
    UNIQUE KEY uk_university_abbr (abbr)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='香港高校字典表';

-- ---------------------------------------------------------------------
-- 2. 地区表（字典表）：香港 18 区
-- ---------------------------------------------------------------------
CREATE TABLE district (
    district_id   TINYINT     NOT NULL AUTO_INCREMENT COMMENT '地区ID，主键',
    district_name VARCHAR(50) NOT NULL                COMMENT '地区名称',
    region        ENUM('香港岛','九龙','新界') NOT NULL COMMENT '所属大区',
    PRIMARY KEY (district_id),
    UNIQUE KEY uk_district_name (district_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='香港地区字典表';

-- ---------------------------------------------------------------------
-- 3. 商品分类表（自关联，支持两级层级分类）
-- ---------------------------------------------------------------------
CREATE TABLE category (
    category_id   INT         NOT NULL AUTO_INCREMENT COMMENT '分类ID，主键',
    category_name VARCHAR(50) NOT NULL                COMMENT '分类名称',
    parent_id     INT         DEFAULT NULL            COMMENT '父分类ID，指向本表；NULL 表示一级分类',
    PRIMARY KEY (category_id),
    UNIQUE KEY uk_category_name (category_name),
    KEY idx_category_parent (parent_id),
    CONSTRAINT fk_category_parent FOREIGN KEY (parent_id) REFERENCES category (category_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品分类表（自关联层级）';

-- ---------------------------------------------------------------------
-- 4. 用户表（研究生）
-- ---------------------------------------------------------------------
CREATE TABLE user (
    user_id       INT          NOT NULL AUTO_INCREMENT COMMENT '用户ID，主键',
    username      VARCHAR(50)  NOT NULL                COMMENT '登录用户名',
    password_hash VARCHAR(255) NOT NULL                COMMENT '密码哈希值（禁止存明文）',
    email         VARCHAR(100) NOT NULL                COMMENT '邮箱',
    nickname      VARCHAR(50)  DEFAULT NULL            COMMENT '昵称',
    university_id INT          DEFAULT NULL            COMMENT '所属大学，外键 -> university',
    district_id   TINYINT      DEFAULT NULL            COMMENT '所在地区，外键 -> district',
    role          ENUM('student','admin') NOT NULL DEFAULT 'student' COMMENT '角色',
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '注册时间',
    last_login_at TIMESTAMP    NULL DEFAULT NULL       COMMENT '最后登录时间',
    PRIMARY KEY (user_id),
    UNIQUE KEY uk_username (username),
    UNIQUE KEY uk_email (email),
    KEY idx_user_university (university_id),
    KEY idx_user_district (district_id),
    CONSTRAINT fk_user_university FOREIGN KEY (university_id) REFERENCES university (university_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_user_district FOREIGN KEY (district_id) REFERENCES district (district_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户（研究生）表';

-- ---------------------------------------------------------------------
-- 5. 商品表（核心业务表）
-- ---------------------------------------------------------------------
CREATE TABLE item (
    item_id        INT           NOT NULL AUTO_INCREMENT COMMENT '商品ID，主键',
    seller_id      INT           NOT NULL                COMMENT '卖家ID，外键 -> user',
    category_id    INT           NOT NULL                COMMENT '分类ID，外键 -> category',
    title          VARCHAR(100)  NOT NULL                COMMENT '商品标题',
    description    TEXT          DEFAULT NULL            COMMENT '商品描述',
    price          DECIMAL(10,2) NOT NULL                COMMENT '售价（港币 HKD）',
    original_price DECIMAL(10,2) DEFAULT NULL            COMMENT '原价（可选）',
    item_condition ENUM('全新','几乎全新','良好','一般','较差') NOT NULL DEFAULT '良好' COMMENT '成色',
    status         ENUM('available','reserved','sold','removed') NOT NULL DEFAULT 'available' COMMENT '状态',
    university_id  INT           DEFAULT NULL            COMMENT '期望交易大学，外键 -> university',
    district_id    TINYINT       DEFAULT NULL            COMMENT '交易地区，外键 -> district',
    view_count     INT           NOT NULL DEFAULT 0      COMMENT '浏览次数',
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
    updated_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (item_id),
    KEY idx_item_seller (seller_id),
    KEY idx_item_category (category_id),
    KEY idx_item_status (status),
    KEY idx_item_district (district_id),
    KEY idx_item_university (university_id),
    KEY idx_item_price (price),
    -- 组合索引：支撑「分类 + 地区」联合过滤这一高频查询
    KEY idx_item_category_district (category_id, district_id),
    CONSTRAINT fk_item_seller FOREIGN KEY (seller_id) REFERENCES user (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_item_category FOREIGN KEY (category_id) REFERENCES category (category_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_item_university FOREIGN KEY (university_id) REFERENCES university (university_id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_item_district FOREIGN KEY (district_id) REFERENCES district (district_id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='二手商品表';

-- ---------------------------------------------------------------------
-- 6. 商品图片表（一个商品可有多张图，1:N）
-- ---------------------------------------------------------------------
CREATE TABLE item_image (
    image_id   INT          NOT NULL AUTO_INCREMENT COMMENT '图片ID，主键',
    item_id    INT          NOT NULL                COMMENT '商品ID，外键 -> item',
    image_url  VARCHAR(255) NOT NULL                COMMENT '图片URL',
    sort_order TINYINT      NOT NULL DEFAULT 0      COMMENT '展示顺序（小在前）',
    PRIMARY KEY (image_id),
    KEY idx_item_image_item (item_id),
    CONSTRAINT fk_item_image_item FOREIGN KEY (item_id) REFERENCES item (item_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='商品图片表';

-- ---------------------------------------------------------------------
-- 7. 留言/询价表
-- ---------------------------------------------------------------------
CREATE TABLE message (
    message_id  BIGINT     NOT NULL AUTO_INCREMENT COMMENT '留言ID，主键',
    item_id     INT        NOT NULL                COMMENT '商品ID，外键 -> item',
    sender_id   INT        NOT NULL                COMMENT '发送者ID，外键 -> user',
    receiver_id INT        NOT NULL                COMMENT '接收者ID（通常是卖家），外键 -> user',
    content     TEXT       NOT NULL                COMMENT '留言内容',
    is_read     TINYINT(1) NOT NULL DEFAULT 0      COMMENT '是否已读（0未读/1已读）',
    created_at  TIMESTAMP  NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '留言时间',
    PRIMARY KEY (message_id),
    KEY idx_message_item (item_id),
    KEY idx_message_sender (sender_id),
    KEY idx_message_receiver (receiver_id),
    KEY idx_message_created (created_at),
    CONSTRAINT fk_message_item FOREIGN KEY (item_id) REFERENCES item (item_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_message_sender FOREIGN KEY (sender_id) REFERENCES user (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_message_receiver FOREIGN KEY (receiver_id) REFERENCES user (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='留言/询价表';

-- ---------------------------------------------------------------------
-- 8. 交易表（与商品 1:1 —— 一件商品最多对应一笔有效交易）
-- ---------------------------------------------------------------------
CREATE TABLE transaction (
    transaction_id INT           NOT NULL AUTO_INCREMENT COMMENT '交易ID，主键',
    item_id        INT           NOT NULL                COMMENT '商品ID，外键 -> item（唯一）',
    buyer_id       INT           NOT NULL                COMMENT '买家ID，外键 -> user',
    seller_id      INT           NOT NULL                COMMENT '卖家ID，外键 -> user',
    agreed_price   DECIMAL(10,2) NOT NULL                COMMENT '成交价（HKD）',
    status         ENUM('pending','reserved','completed','cancelled') NOT NULL DEFAULT 'pending' COMMENT '交易状态',
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发起时间',
    completed_at   TIMESTAMP     NULL DEFAULT NULL       COMMENT '完成时间',
    PRIMARY KEY (transaction_id),
    UNIQUE KEY uk_transaction_item (item_id),
    KEY idx_transaction_buyer (buyer_id),
    KEY idx_transaction_seller (seller_id),
    KEY idx_transaction_status (status),
    CONSTRAINT fk_transaction_item FOREIGN KEY (item_id) REFERENCES item (item_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_transaction_buyer FOREIGN KEY (buyer_id) REFERENCES user (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_transaction_seller FOREIGN KEY (seller_id) REFERENCES user (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='交易记录表';

-- ---------------------------------------------------------------------
-- 9. 收藏表（可选扩展，用于演示 用户-商品 的 M:N 关系）
--    复合主键 (user_id, item_id) 天然防止重复收藏。
-- ---------------------------------------------------------------------
CREATE TABLE favorite (
    user_id    INT       NOT NULL COMMENT '用户ID，外键 -> user（联合主键之一）',
    item_id    INT       NOT NULL COMMENT '商品ID，外键 -> item（联合主键之一）',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '收藏时间',
    PRIMARY KEY (user_id, item_id),
    KEY idx_favorite_item (item_id),
    CONSTRAINT fk_favorite_user FOREIGN KEY (user_id) REFERENCES user (user_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_favorite_item FOREIGN KEY (item_id) REFERENCES item (item_id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='收藏表（用户-商品 M:N 关联表）';

