#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
香港高校研究生二手交易平台 —— 模拟数据生成脚本
==================================================

"""

import random
import hashlib
from datetime import datetime, timedelta

random.seed(20261117)  # 固定种子，保证可复现

OUT_FILE = "02_mock_data.sql"

# ----------------------------------------------------------------------
# 1. 基础字典数据
# ----------------------------------------------------------------------

UNIVERSITIES = [
    ("香港大学", "HKU"),
    ("香港中文大学", "CUHK"),
    ("香港科技大学", "HKUST"),
    ("香港理工大学", "PolyU"),
    ("香港城市大学", "CityU"),
    ("香港浸会大学", "HKBU"),
    ("岭南大学", "LingU"),
    ("香港教育大学", "EdUHK"),
    ("香港都会大学", "HKMU"),
]

DISTRICTS = [
    ("中西区", "香港岛"), ("湾仔区", "香港岛"), ("东区", "香港岛"), ("南区", "香港岛"),
    ("油尖旺区", "九龙"), ("深水埗区", "九龙"), ("九龙城区", "九龙"),
    ("黄大仙区", "九龙"), ("观塘区", "九龙"),
    ("荃湾区", "新界"), ("屯门区", "新界"), ("元朗区", "新界"), ("北区", "新界"),
    ("大埔区", "新界"), ("西贡区", "新界"), ("沙田区", "新界"), ("葵青区", "新界"),
    ("离岛区", "新界"),
]

CATEGORY_TREE = {
    "电子产品": ["手机", "电脑/平板", "摄影器材"],
    "书籍教材": ["专业教材", "考试资料", "期刊论文"],
    "家居生活": ["小家电", "家具", "厨房用品"],
    "衣物鞋包": ["服饰", "鞋履", "箱包"],
    "运动户外": ["健身器材", "球类装备", "露营用品"],
    "乐器":     ["键盘乐器", "弦乐器"],
    "数码配件": ["耳机", "充电与线材", "存储设备"],
    "其他":     ["文具", "杂货"],
}

ITEM_SAMPLES = {
    "手机":     ["iPhone 13 128G", "iPhone 14 256G", "Samsung Galaxy S22", "小米 13", "Google Pixel 7", "华为 P50"],
    "电脑/平板": ["MacBook Air M1", "MacBook Pro 14", "ThinkPad X1 Carbon", "Surface Laptop 4", "iPad Pro 11", "Dell XPS 13"],
    "摄影器材":  ["Canon EOS R6", "Sony A7 III", "Nikon Z6 II", "Fujifilm X-T4", "GoPro Hero 11"],
    "专业教材":  ["《数据库系统概念》", "《算法导论》", "《机器学习》周志华", "《统计学习方法》", "《计算机组成原理》"],
    "考试资料":  ["CFA Level 1 Notes", "雅思剑桥真题 17", "GRE 真题集", "FRM 备考资料", "GMAT OG 2024"],
    "期刊论文":  ["IEEE 论文集打印版", "Nature 期刊合集", "学术论文文献打印本"],
    "小家电":   ["小米空气净化器", "Dyson 吸尘器", "飞利浦护眼台灯", "美的电热水壶", "戴森吹风机"],
    "家具":     ["宜家书桌", "宜家转椅", "单人床架", "折叠衣柜", "床头柜"],
    "厨房用品":  ["电饭煲", "电磁炉", "不粘锅套装", "便携榨汁机", "电蒸锅"],
    "服饰":     ["优衣库羽绒服", "ZARA 大衣", "Nike 卫衣", "Uniqlo 衬衫"],
    "鞋履":     ["Nike Air Force 1", "Adidas 运动鞋", "Converse 帆布鞋", "New Balance 跑鞋"],
    "箱包":     ["TUMI 双肩包", "Samsonite 登机箱", "帆布托特包", "公文电脑包"],
    "健身器材":  ["可调节哑铃套装", "瑜伽垫", "弹力带套装", "健腹轮", "筋膜枪"],
    "球类装备":  ["羽毛球拍", "网球拍", "篮球", "乒乓球拍套装"],
    "露营用品":  ["双人帐篷", "睡袋", "折叠桌椅套装", "露营灯"],
    "键盘乐器":  ["雅马哈电子琴", "卡西欧电钢琴", "MIDI 键盘"],
    "弦乐器":   ["民谣吉他", "尤克里里", "小提琴", "电吉他"],
    "耳机":     ["AirPods Pro 2", "Sony WH-1000XM5", "Bose QC45", "小米降噪耳机"],
    "充电与线材": ["Anker 65W 快充头", "Type-C 数据线", "MagSafe 充电器", "20000mAh 移动电源"],
    "存储设备":  ["三星 1TB 移动硬盘", "SanDisk U盘 128G", "SD 卡 256G", "西部数据移动硬盘"],
    "文具":     ["Muji 笔记本套装", "LAMY 钢笔", "文件夹收纳套装"],
    "杂货":     ["透明收纳箱", "衣架套装", "桌面收纳架", "热水袋"],
}

PRICE_BAND = {
    "电子产品": (800, 5000),
    "书籍教材": (30, 300),
    "家居生活": (50, 800),
    "衣物鞋包": (50, 500),
    "运动户外": (50, 600),
    "乐器":     (200, 2000),
    "数码配件": (50, 1500),
    "其他":     (10, 200),
}

CONDITIONS = ["全新", "几乎全新", "良好", "一般", "较差"]

SURNAMES = ["陈", "李", "张", "王", "刘", "黄", "林", "吴", "周", "郑",
            "梁", "何", "罗", "许", "曾", "邓", "冯", "蔡", "郭", "钟"]
GIVEN_CHARS = ["伟", "芳", "娜", "敏", "静", "磊", "军", "洋", "勇", "艳",
               "杰", "涛", "明", "超", "秀英", "志强", "丽", "建华", "雪", "文轩"]

MESSAGE_POOL = [
    "你好，请问这个还在吗？",
    "可以便宜一点吗？",
    "方便约时间看下实物吗？",
    "可以约在港大附近面交吗？",
    "请问什么时候方便交易？",
    "东西是几成新的？",
    "可以多发几张照片吗？",
    "价格还可以再谈吗？",
    "我也是研究生，想买这个，还在吗？",
    "今天下午能取吗？",
    "有原包装和发票吗？",
    "能否接受小刀？",
]

DESCRIPTIONS = [
    "因毕业离港，低价转让，保存良好。",
    "几乎没怎么用过，功能一切正常。",
    "成色如图，支持当面验货。",
    "搬家急出，可小刀，非诚勿扰。",
    "闲置物品，欢迎私聊咨询。",
    "原价购入，现低价出，附赠配件。",
]

# ----------------------------------------------------------------------
# 2. 工具函数
# ----------------------------------------------------------------------

def esc(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "''") + "'"


def sha(pw):
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def rand_date(days_back, hour=20):
    base = datetime(2026, 11, 17, hour, 0, 0)  # 以今天为基准
    delta = timedelta(days=random.randint(0, days_back),
                      hours=random.randint(0, 3),
                      minutes=random.randint(0, 59))
    return (base - delta).strftime("%Y-%m-%d %H:%M:%S")


# ----------------------------------------------------------------------
# 3. 构造结构化数据（Python 列表）
# ----------------------------------------------------------------------

categories = []   
cid = 1
parent_map = {}   
leaf_to_top = {}  
for top, leaves in CATEGORY_TREE.items():
    parent_map[top] = cid
    categories.append((cid, top, None))
    cid += 1
    for leaf in leaves:
        leaf_to_top[leaf] = top
        categories.append((cid, leaf, parent_map[top]))
        cid += 1

NUM_USERS = 100
users = []  # (user_id, username, nickname, email, university_id, district_id)
seen_names = set()
for i in range(1, NUM_USERS + 1):
    name = random.choice(SURNAMES) + random.choice(GIVEN_CHARS)
    while name in seen_names:
        name = random.choice(SURNAMES) + random.choice(GIVEN_CHARS)
    seen_names.add(name)
    username = f"student{i:04d}"
    email = f"{username}@example.hk"
    univ_id = random.randint(1, len(UNIVERSITIES))
    dist_id = random.randint(1, len(DISTRICTS))
    users.append((i, username, name, email, univ_id, dist_id))

NUM_ITEMS = 300
items = []  # (item_id, seller_id, category_id, title, desc, price, original, condition, status, univ_id, dist_id, view_count, created_at)
leaf_names = list(ITEM_SAMPLES.keys())
leaf_cid = {name: cid_ for cid_, name, _ in categories if name in leaf_names}

for i in range(1, NUM_ITEMS + 1):
    seller_id = random.randint(1, NUM_USERS)
    leaf = random.choice(leaf_names)
    category_id = leaf_cid[leaf]
    base_title = random.choice(ITEM_SAMPLES[leaf])
    title = base_title  
    desc = random.choice(DESCRIPTIONS)
    top = leaf_to_top[leaf]
    lo, hi = PRICE_BAND[top]
    price = round(random.uniform(lo, hi), 2)
    original = round(price * random.uniform(1.2, 1.8), 2) if random.random() < 0.6 else None
    condition = random.choice(CONDITIONS)
    r = random.random()
    if r < 0.70:
        status = "available"
    elif r < 0.80:
        status = "reserved"
    elif r < 0.95:
        status = "sold"
    else:
        status = "removed"
    univ_id = random.randint(1, len(UNIVERSITIES))
    dist_id = random.randint(1, len(DISTRICTS))
    view_count = random.randint(0, 300)
    created_at = rand_date(180)
    items.append((i, seller_id, category_id, title, desc, price, original,
                  condition, status, univ_id, dist_id, view_count, created_at))

transactions = []  # (transaction_id, item_id, buyer_id, seller_id, agreed_price, status, created_at, completed_at)
tid = 1
status_to_tx = {"reserved": "reserved", "sold": "completed"}
for item in items:
    item_id, seller_id, _, _, _, price, _, _, status, _, _, _, created_at = item
    if status not in status_to_tx:
        continue
    buyer_id = random.randint(1, NUM_USERS)
    while buyer_id == seller_id:
        buyer_id = random.randint(1, NUM_USERS)
    agreed = round(price * random.uniform(0.9, 1.0), 2)
    tx_status = status_to_tx[status]
    completed_at = created_at if tx_status == "completed" else None
    transactions.append((tid, item_id, buyer_id, seller_id, agreed, tx_status,
                         created_at, completed_at))
    tid += 1

NUM_MESSAGES = 250
messages = []  # (message_id, item_id, sender_id, receiver_id, content, is_read, created_at)
for i in range(1, NUM_MESSAGES + 1):
    item = random.choice(items)
    item_id, seller_id = item[0], item[1]
    sender_id = random.randint(1, NUM_USERS)
    while sender_id == seller_id:
        sender_id = random.randint(1, NUM_USERS)
    content = random.choice(MESSAGE_POOL)
    is_read = random.choice([0, 0, 0, 1])  
    created_at = rand_date(90)
    messages.append((i, item_id, sender_id, seller_id, content, is_read, created_at))

NUM_FAVORITES = 180
favorites = []  # (user_id, item_id)
seen_fav = set()
while len(favorites) < NUM_FAVORITES:
    u = random.randint(1, NUM_USERS)
    it = random.choice(items)[0]
    if (u, it) not in seen_fav:
        seen_fav.add((u, it))
        favorites.append((u, it))

# ----------------------------------------------------------------------
# 4. 写出 SQL 文件
# ----------------------------------------------------------------------

L = []
L.append("-- 香港高校研究生二手交易平台 —— 模拟数据（由 02_mock_data.py 自动生成）")
L.append("-- 请先执行 01_schema.sql 建库建表，再执行本文件。")
L.append("USE hk_secondhand;")
L.append("SET NAMES utf8mb4;")
L.append("")
L.append("-- 关闭外键检查，加快批量插入（数据已保证引用一致）")
L.append("SET FOREIGN_KEY_CHECKS = 0;")
L.append("")

# 大学
L.append("-- ---- university ----")
rows = [f"({i}, {esc(name)}, {esc(abbr)})" for i, (name, abbr) in enumerate(UNIVERSITIES, 1)]
L.append("INSERT INTO university (university_id, university_name, abbr) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 地区
L.append("-- ---- district ----")
rows = [f"({i}, {esc(name)}, {esc(region)})" for i, (name, region) in enumerate(DISTRICTS, 1)]
L.append("INSERT INTO district (district_id, district_name, region) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 分类
L.append("-- ---- category ----")
rows = [f"({cid_}, {esc(name)}, {str(parent) if parent else 'NULL'})"
        for cid_, name, parent in categories]
L.append("INSERT INTO category (category_id, category_name, parent_id) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 用户
L.append("-- ---- user ----")
rows = []
for uid, username, name, email, univ, dist in users:
    pw = sha("password123" + username)
    rows.append(f"({uid}, {esc(username)}, {esc(pw)}, {esc(email)}, {esc(name)}, {univ}, {dist}, 'student')")
L.append("INSERT INTO user (user_id, username, password_hash, email, nickname, university_id, district_id, role) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 商品
L.append("-- ---- item ----")
rows = []
for it in items:
    (iid, seller, cat, title, desc, price, original, cond, status, univ, dist, view, created) = it
    orig = f"{original:.2f}" if original is not None else "NULL"
    rows.append(f"({iid}, {seller}, {cat}, {esc(title)}, {esc(desc)}, {price:.2f}, {orig}, "
                f"{esc(cond)}, {esc(status)}, {univ}, {dist}, {view}, {esc(created)})")
L.append("INSERT INTO item (item_id, seller_id, category_id, title, description, price, original_price, item_condition, status, university_id, district_id, view_count, created_at) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 交易
L.append("-- ---- transaction ----")
rows = []
for tx in transactions:
    (tid_, item_id, buyer, seller, agreed, status, created, completed) = tx
    comp = esc(completed) if completed else "NULL"
    rows.append(f"({tid_}, {item_id}, {buyer}, {seller}, {agreed:.2f}, {esc(status)}, {esc(created)}, {comp})")
L.append("INSERT INTO transaction (transaction_id, item_id, buyer_id, seller_id, agreed_price, status, created_at, completed_at) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 留言
L.append("-- ---- message ----")
rows = []
for m in messages:
    (mid, item_id, sender, receiver, content, is_read, created) = m
    rows.append(f"({mid}, {item_id}, {sender}, {receiver}, {esc(content)}, {is_read}, {esc(created)})")
L.append("INSERT INTO message (message_id, item_id, sender_id, receiver_id, content, is_read, created_at) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

# 收藏
L.append("-- ---- favorite ----")
rows = [f"({u}, {it})" for u, it in favorites]
L.append("INSERT INTO favorite (user_id, item_id) VALUES")
L.append(",\n".join(rows) + ";")
L.append("")

L.append("SET FOREIGN_KEY_CHECKS = 1;")
L.append("")

with open(OUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n".join(L))

# ----------------------------------------------------------------------
# 5. 统计
# ----------------------------------------------------------------------
print("生成完成 ->", OUT_FILE)
print(f"  大学：{len(UNIVERSITIES)}")
print(f"  地区：{len(DISTRICTS)}")
print(f"  分类：{len(categories)}（一级 {len(CATEGORY_TREE)} + 二级 {len(leaf_names)}）")
print(f"  用户：{len(users)}")
print(f"  商品：{len(items)}")
print(f"  交易：{len(transactions)}")
print(f"  留言：{len(messages)}")
print(f"  收藏：{len(favorites)}")
