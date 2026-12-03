-- =====================================================================
--  香港高校研究生二手交易平台 —— 索引与查询示例
-- =====================================================================

PRAGMA foreign_keys = ON;

-- =====================================================================
-- 查询示例
-- =====================================================================

-- ---------------------------------------------------------------
-- Q1. 多条件搜索：按「分类 + 地区 + 价格区间」过滤商品
-- ---------------------------------------------------------------
SELECT i.item_id, i.title, i.price, i.status, i.view_count,
       c.category_name, d.district_name
FROM item i
JOIN category c ON i.category_id = c.category_id
JOIN district d ON i.district_id = d.district_id
WHERE i.status = 'available'
  AND c.category_name = '手机'                 
  AND d.district_name = '黄大仙区'            
  AND i.price BETWEEN 500 AND 4000          
ORDER BY i.view_count DESC
LIMIT 20;

-- 用 EXPLAIN QUERY PLAN 看执行计划（应看到 idx_item_category_district 被使用）：
EXPLAIN QUERY PLAN
SELECT i.item_id, i.title, i.price
FROM item i
JOIN category c ON i.category_id = c.category_id
JOIN district d ON i.district_id = d.district_id
WHERE i.status = 'available'
  AND c.category_name = '手机'
  AND d.district_name = '黄大仙区';


-- ---------------------------------------------------------------
-- Q2. 按「大学」维度浏览商品
-- ---------------------------------------------------------------
SELECT i.item_id, i.title, i.price, u.university_name
FROM item i
JOIN university u ON i.university_id = u.university_id
WHERE u.abbr = 'HKU'
  AND i.status = 'available'
ORDER BY i.created_at DESC
LIMIT 20;


-- ---------------------------------------------------------------
-- Q3. 商品详情页：商品信息 + 卖家 + 学校 + 地区 + 成色
-- ---------------------------------------------------------------
SELECT i.item_id, i.title, i.description, i.price, i.original_price,
       i.item_condition, i.status, i.view_count,
       seller.nickname AS seller_name,
       u.university_name AS seller_university,
       d.district_name  AS item_district,
       c.category_name
FROM item i
JOIN "user" seller      ON i.seller_id = seller.user_id
JOIN category c         ON i.category_id = c.category_id
LEFT JOIN university u  ON i.university_id = u.university_id
LEFT JOIN district d    ON i.district_id = d.district_id
WHERE i.item_id = 1;


-- ---------------------------------------------------------------
-- Q4. 「我的商品」页：某卖家发布的全部商品（含每条商品收到多少留言）
-- ---------------------------------------------------------------
SELECT i.item_id, i.title, i.price, i.status,
       COUNT(m.message_id) AS msg_count
FROM item i
LEFT JOIN message m ON m.item_id = i.item_id
WHERE i.seller_id = 1
GROUP BY i.item_id, i.title, i.price, i.status
ORDER BY i.created_at DESC;


-- ---------------------------------------------------------------
-- Q5. 某件商品的留言/询价列表（按时间倒序，附发送者昵称）
-- ---------------------------------------------------------------
SELECT m.message_id, m.content, m.is_read, m.created_at,
       u.nickname AS sender_name
FROM message m
JOIN "user" u ON m.sender_id = u.user_id
WHERE m.item_id = 1
ORDER BY m.created_at DESC;


-- ---------------------------------------------------------------
-- Q6. 收藏列表（M:N 关系，通过 favorite 关联表 + JOIN 取商品信息）
-- ---------------------------------------------------------------
SELECT f.item_id, i.title, i.price, i.status
FROM favorite f
JOIN item i ON f.item_id = i.item_id
WHERE f.user_id = 2
ORDER BY f.created_at DESC;


-- ---------------------------------------------------------------
-- Q7. 聚合统计：每个一级分类下有多少件在售商品
-- ---------------------------------------------------------------
SELECT parent.category_name AS top_category,
       COUNT(i.item_id)     AS available_count
FROM item i
JOIN category child  ON i.category_id = child.category_id
LEFT JOIN category parent ON child.parent_id = parent.category_id
WHERE i.status = 'available'
GROUP BY parent.category_name
ORDER BY available_count DESC;


-- ---------------------------------------------------------------
-- Q8. 聚合统计：各大学注册用户数（可按人数排序，用于运营/演示）
-- ---------------------------------------------------------------
SELECT u.university_name, COUNT(usr.user_id) AS user_count
FROM university u
LEFT JOIN "user" usr ON usr.university_id = u.university_id
GROUP BY u.university_id, u.university_name
ORDER BY user_count DESC;


-- ---------------------------------------------------------------
-- Q9. 关键词搜索
-- ---------------------------------------------------------------
SELECT item_id, title, price
FROM item
WHERE title LIKE '%MacBook%' OR description LIKE '%MacBook%'
ORDER BY created_at DESC
LIMIT 20;


-- =====================================================================
-- 事务处理示例
-- =====================================================================
-- 场景：买家「下单预订」某件商品。这一步需要同时做两件事，必须要么全成功、
--       要么全失败（原子性）：
--         1) 把商品状态从 available 改为 reserved；
--         2) 插入一条交易记录。

-- 重置演示数据
DELETE FROM "transaction" WHERE item_id = 10;
UPDATE item SET status = 'available' WHERE item_id = 10;

BEGIN;

SELECT item_id, status
FROM item
WHERE item_id = 10;

UPDATE item
SET status = 'reserved'
WHERE item_id = 10
  AND status = 'available';      

INSERT INTO "transaction" (item_id, buyer_id, seller_id, agreed_price, status)
VALUES (10, 3, 1, 880.00, 'reserved');

COMMIT;


