"""DSC5003 Track 1 backend. Run: python app.py. See README.md."""
from decimal import Decimal, InvalidOperation
import getpass
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit

import pymysql
from dotenv import dotenv_values, set_key
from flask import Flask, jsonify, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

ROOT = Path(__file__).resolve().parent
SETTINGS = {**dotenv_values(ROOT / ".env"), **os.environ}
if not SETTINGS.get("SECRET_KEY"):
    SETTINGS["SECRET_KEY"] = secrets.token_hex(32)
    set_key(str(ROOT / ".env"), "SECRET_KEY", SETTINGS["SECRET_KEY"])
    (ROOT / ".env").chmod(0o600)

app = Flask(__name__)
app.secret_key = SETTINGS["SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=SETTINGS.get("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=128 * 1024,
)
app.json.ensure_ascii = False
DUMMY_PASSWORD_HASH = generate_password_hash("dummy-login-check")
DB_PASSWORD = SETTINGS.get("DB_PASSWORD")
ALLOWED_ORIGINS = {
    value.strip().rstrip("/")
    for value in SETTINGS.get("CLIENT_ORIGINS", "").split(",") if value.strip()
}


def get_connection():
    if DB_PASSWORD is None:
        raise RuntimeError("DB_PASSWORD is not configured; start with python app.py or set .env")
    return pymysql.connect(
        host=SETTINGS.get("DB_HOST", "127.0.0.1"),
        port=int(SETTINGS.get("DB_PORT", "3306")),
        user=SETTINGS.get("DB_USER", "root"),
        password=DB_PASSWORD,
        database=SETTINGS.get("DB_NAME", "hk_secondhand"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=5, read_timeout=15, write_timeout=15,
    )


@app.before_request
def check_request():
    if not request.path.startswith("/api/"):
        return
    origin = request.headers.get("Origin")
    if origin and origin != request.host_url.rstrip("/") and origin not in ALLOWED_ORIGINS:
        if request.method not in ("GET", "HEAD"):
            return auth_error("ORIGIN_FORBIDDEN", "前端地址未在允许列表中", 403)
    if request.method == "OPTIONS":
        return "", 204
    if any(type(v) is int and v > 2147483647 for v in (request.view_args or {}).values()):
        return auth_error("NOT_FOUND", "编号超出范围", 404)
    user_id = session.get("user_id")
    if user_id is not None:
        connection = get_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT user_id FROM `user` WHERE user_id = %s", (user_id,))
                if cursor.fetchone() is None:
                    session.clear()
        finally:
            connection.close()


@app.after_request
def set_response_headers(response):
    if response.is_json:
        response.headers["Content-Type"] = "application/json; charset=utf-8"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        origin = request.headers.get("Origin")
        if origin in ALLOWED_ORIGINS:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, OPTIONS"
            response.vary.add("Origin")
    return response


@app.errorhandler(HTTPException)
def http_error(error):
    response = error.get_response()
    response.set_data(app.json.dumps({
        "success": False,
        "error": {"code": error.name.upper().replace(" ", "_"), "message": error.description}
    }))
    response.content_type = "application/json; charset=utf-8"
    return response


@app.errorhandler(pymysql.MySQLError)
def database_error(error):
    if error.args and error.args[0] in (1205, 1213):
        return auth_error("RETRY_TRANSACTION", "操作冲突，请稍后重试", 409)
    if isinstance(error, pymysql.IntegrityError):
        return auth_error("DATA_CONFLICT", "数据关联或唯一性约束冲突", 409)
    app.logger.exception("Database request failed")
    return auth_error("DATABASE_UNAVAILABLE", "数据库暂时不可用，请检查连接", 503)


@app.errorhandler(500)
def internal_error(error):
    return auth_error("INTERNAL_ERROR", "服务发生错误，请查看服务端日志", 500)


@app.get("/")
def index():
    return jsonify({"success": True, "data": {"service": "DSC5003 backend", "items": "/api/items"}})


def pagination():
    try:
        page = int(request.args.get("page", "1"))
        size = int(request.args.get("page_size", "20"))
        if not 1 <= page <= 1000000 or not 1 <= size <= 100:
            raise ValueError
        return page, size
    except ValueError:
        raise ValueError("page 必须为 1 至 1000000，page_size 必须为 1 至 100")


def money_value(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError("金额格式不正确")
    raw = str(value)
    if len(raw) > 32:
        raise ValueError("金额过长")
    try:
        amount = Decimal(raw)
        if not amount.is_finite() or not 0 <= amount <= Decimal("99999999.99"):
            raise ValueError("金额超出范围")
        if amount != amount.quantize(Decimal("0.01")):
            raise ValueError("金额最多保留两位小数")
        return amount
    except InvalidOperation:
        raise ValueError("金额格式不正确") from None


@app.get("/api/items")
def get_items():
    conditions = ["i.status = %s"]
    params = ["available"]
    try:
        page, size = pagination()
        keyword = request.args.get("keyword", "").strip()
        if len(keyword) > 100:
            raise ValueError("关键词最多 100 个字符")
        if keyword:
            conditions.append("(i.title LIKE %s OR i.description LIKE %s)")
            params.extend([f"%{keyword}%", f"%{keyword}%"])
        for field in ("category_id", "university_id", "district_id"):
            value = request.args.get(field)
            if value is not None:
                try:
                    number = int(value)
                    if not 1 <= number <= 2147483647:
                        raise ValueError
                except ValueError:
                    raise ValueError(f"{field} 必须是正整数") from None
                if field == "category_id":
                    conditions.append("(i.category_id = %s OR c.parent_id = %s)")
                    params.extend([number, number])
                else:
                    conditions.append(f"i.{field} = %s")
                    params.append(number)
        amounts = {}
        for key, operator in (("min_price", ">="), ("max_price", "<=")):
            if key in request.args:
                amounts[key] = money_value(request.args[key])
                conditions.append(f"i.price {operator} %s")
                params.append(amounts[key])
        if amounts.get("min_price", 0) > amounts.get("max_price", Decimal("99999999.99")):
            raise ValueError("最低价格不能高于最高价格")
    except ValueError as error:
        return auth_error("INVALID_PARAMETER", str(error), 400)
    orders = {
        "newest": "i.created_at DESC, i.item_id DESC",
        "price_asc": "i.price ASC, i.item_id DESC",
        "price_desc": "i.price DESC, i.item_id DESC",
    }
    sort = request.args.get("sort", "newest")
    if sort not in orders:
        return auth_error("INVALID_PARAMETER", "sort 必须为 newest、price_asc 或 price_desc", 400)
    joins = """
        FROM item AS i
        JOIN category AS c ON i.category_id = c.category_id
        LEFT JOIN university AS un ON i.university_id = un.university_id
        LEFT JOIN district AS d ON i.district_id = d.district_id
        WHERE """ + " AND ".join(conditions)
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total " + joins, params)
            total = cursor.fetchone()["total"]
            cursor.execute("""
                SELECT i.item_id, i.seller_id, i.category_id, i.title,
                       i.price, i.item_condition, i.status,
                       i.university_id, i.district_id, c.category_name,
                       un.university_name AS trading_university, d.district_name
            """ + joins + " ORDER BY " + orders[sort] + " LIMIT %s OFFSET %s",
                params + [size, (page - 1) * size])
            items = cursor.fetchall()
        for item in items:
            item["price"] = format(item["price"], ".2f")
        return jsonify({"success": True, "data": items, "meta": {
            "page": page, "page_size": size, "total": total,
            "total_pages": (total + size - 1) // size
        }})
    finally:
        connection.close()


@app.get("/api/items/<int:item_id>")
def get_item_detail(item_id):
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT i.item_id, i.seller_id, i.category_id,
                       i.title, i.description,
                       i.price, i.original_price,
                       i.item_condition, i.status,
                       i.university_id, i.district_id,
                       i.view_count, i.created_at, i.updated_at,
                       u.nickname AS seller_name,
                       c.category_name,
                       un.university_name AS trading_university,
                       d.district_name
                FROM item AS i
                JOIN `user` AS u ON i.seller_id = u.user_id
                JOIN category AS c ON i.category_id = c.category_id
                LEFT JOIN university AS un
                    ON i.university_id = un.university_id
                LEFT JOIN district AS d
                    ON i.district_id = d.district_id
                WHERE i.item_id = %s
                  AND i.status <> 'removed'
            """, (item_id,))
            item = cursor.fetchone()

            if item is None:
                return jsonify({
                    "success": False,
                    "error": {
                        "code": "ITEM_NOT_FOUND",
                        "message": "商品不存在或已下架"
                    }
                }), 404

            cursor.execute("""
                SELECT image_id, image_url, sort_order
                FROM item_image
                WHERE item_id = %s
                ORDER BY sort_order, image_id
            """, (item_id,))
            item["images"] = cursor.fetchall()

        for field in ("price", "original_price"):
            if item[field] is not None:
                item[field] = format(item[field], ".2f")

        for field in ("created_at", "updated_at"):
            if item[field] is not None:
                item[field] = item[field].isoformat()

        return jsonify({"success": True, "data": item})
    finally:
        connection.close()



@app.get("/api/options")
def get_options():
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT university_id, university_name, abbr
                FROM university
                ORDER BY university_id
            """)
            universities = cursor.fetchall()

            cursor.execute("""
                SELECT district_id, district_name, region
                FROM district
                ORDER BY district_id
            """)
            districts = cursor.fetchall()

            cursor.execute("""
                SELECT category_id, category_name, parent_id
                FROM category
                ORDER BY category_id
            """)
            categories = cursor.fetchall()

        return jsonify({
            "success": True,
            "data": {
                "universities": universities,
                "districts": districts,
                "categories": categories
            }
        })
    finally:
        connection.close()



@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True)

    def fail(code, message, status=400):
        return jsonify({
            "success": False,
            "error": {"code": code, "message": message}
        }), status

    if not isinstance(data, dict):
        return fail("INVALID_INPUT", "请提交 JSON 对象")

    fields = {}
    limits = {"username": 50, "email": 100, "nickname": 50}

    for field, limit in limits.items():
        value = data.get(field, "")
        if not isinstance(value, str):
            return fail("INVALID_INPUT", f"{field} 必须是文字")
        value = value.strip()
        if len(value) > limit:
            return fail("INVALID_INPUT", f"{field} 最多 {limit} 个字符")
        fields[field] = value

    if not fields["username"] or not fields["email"]:
        return fail("INVALID_INPUT", "用户名和邮箱不能为空")

    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", fields["email"]):
        return fail("INVALID_INPUT", "邮箱格式不正确")

    password = data.get("password")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        return fail("INVALID_INPUT", "密码长度必须为 8 至 128 个字符")

    ids = {}
    for field in ("university_id", "district_id"):
        value = data.get(field)
        if value is not None:
            if type(value) is not int or not 1 <= value <= 2147483647:
                return fail("INVALID_INPUT", f"{field} 必须是正整数或 null")
        ids[field] = value

    password_hash = generate_password_hash(password)
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO `user`
                    (username, password_hash, email, nickname,
                     university_id, district_id, role)
                VALUES (%s, %s, %s, %s, %s, %s, 'student')
            """, (
                fields["username"],
                password_hash,
                fields["email"],
                fields["nickname"] or None,
                ids["university_id"],
                ids["district_id"]
            ))
            user_id = cursor.lastrowid

        connection.commit()

        return jsonify({
            "success": True,
            "data": {
                "user_id": user_id,
                "username": fields["username"],
                "nickname": fields["nickname"] or None,
                "university_id": ids["university_id"],
                "district_id": ids["district_id"],
                "role": "student"
            }
        }), 201

    except pymysql.IntegrityError as error:
        connection.rollback()
        if error.args[0] == 1062:
            return fail("USER_EXISTS", "用户名或邮箱已存在", 409)
        if error.args[0] == 1452:
            return fail("INVALID_REFERENCE", "所选大学或地区不存在")
        raise
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()



@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return auth_error("INVALID_INPUT", "请提交 JSON 对象", 400)

    username = data.get("username")
    password = data.get("password")

    if (
        not isinstance(username, str)
        or not username.strip()
        or len(username) > 50
        or not isinstance(password, str)
        or not 1 <= len(password) <= 128
    ):
        return auth_error("INVALID_INPUT", "请填写有效的用户名和密码", 400)

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT user_id, username, nickname, role, password_hash
                FROM `user`
                WHERE username = %s
            """, (username.strip(),))
            user = cursor.fetchone()

            # 用户不存在时仍进行一次密码哈希校验。
            stored_hash = user["password_hash"] if user else DUMMY_PASSWORD_HASH
            legacy = bool(re.fullmatch(r"[0-9a-fA-F]{64}", stored_hash))

            if legacy:
                candidate = hashlib.sha256(password.encode("utf-8")).hexdigest()
                valid = hmac.compare_digest(candidate, stored_hash.lower())
            elif stored_hash.startswith(("scrypt:", "pbkdf2:")):
                valid = check_password_hash(stored_hash, password)
            else:
                valid = False

            if user is None or not valid:
                return auth_error(
                    "INVALID_CREDENTIALS", "用户名或密码错误", 401
                )

            # 模拟账号首次登录成功后，升级旧密码哈希。
            if legacy:
                cursor.execute("""
                    UPDATE `user`
                    SET password_hash = %s
                    WHERE user_id = %s
                """, (generate_password_hash(password), user["user_id"]))

            cursor.execute("""
                UPDATE `user`
                SET last_login_at = CURRENT_TIMESTAMP
                WHERE user_id = %s
            """, (user["user_id"],))

        connection.commit()
        session.clear()
        session["user_id"] = user["user_id"]

        return jsonify({
            "success": True,
            "data": {
                "user_id": user["user_id"],
                "username": user["username"],
                "nickname": user["nickname"],
                "role": user["role"]
            }
        })
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def auth_error(code, message, status):
    return jsonify({
        "success": False,
        "error": {"code": code, "message": message}
    }), status


@app.get("/api/auth/me")
def current_user():
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT user_id, username, nickname, role,
                       university_id, district_id
                FROM `user`
                WHERE user_id = %s
            """, (user_id,))
            user = cursor.fetchone()

        if user is None:
            session.clear()
            return auth_error("AUTH_REQUIRED", "账号不存在，请重新登录", 401)

        return jsonify({"success": True, "data": user})
    finally:
        connection.close()


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({
        "success": True,
        "data": {"message": "已退出登录"}
    })



@app.post("/api/items")
def create_item():
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return auth_error("INVALID_INPUT", "请提交 JSON 对象", 400)

    title = data.get("title")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
        return auth_error("INVALID_INPUT", "商品标题必须为 1 至 100 个字符", 400)
    title = title.strip()

    description = data.get("description", "")
    if not isinstance(description, str):
        return auth_error("INVALID_INPUT", "商品描述必须是文字", 400)
    if len(description.encode("utf-8")) > 60000:
        return auth_error("INVALID_INPUT", "商品描述过长", 400)

    condition = data.get("item_condition", "良好")
    if condition not in ("全新", "几乎全新", "良好", "一般", "较差"):
        return auth_error("INVALID_INPUT", "商品成色不合法", 400)

    amounts = {}
    try:
        amounts["price"] = money_value(data.get("price"))
        amounts["original_price"] = (
            None if data.get("original_price") is None
            else money_value(data["original_price"])
        )
    except ValueError as error:
        return auth_error("INVALID_INPUT", str(error), 400)

    ids = {}
    for field in ("category_id", "university_id", "district_id"):
        value = data.get(field)
        if value is None and field != "category_id":
            ids[field] = None
            continue
        if type(value) is not int or not 1 <= value <= 2147483647:
            return auth_error("INVALID_INPUT", f"{field} 必须是有效编号", 400)
        ids[field] = value

    images = data.get("images", [])
    if not isinstance(images, list) or len(images) > 8:
        return auth_error("INVALID_INPUT", "images 必须是最多 8 个图片 URL 的数组", 400)
    for url in images:
        if not isinstance(url, str) or len(url) > 255:
            return auth_error("INVALID_INPUT", "图片地址格式不正确", 400)
        try:
            parsed = urlsplit(url)
        except ValueError:
            return auth_error("INVALID_INPUT", "图片地址格式不正确", 400)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return auth_error("INVALID_INPUT", "图片地址必须以 http:// 或 https:// 开头", 400)

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT user_id FROM `user` WHERE user_id = %s",
                (user_id,)
            )
            if cursor.fetchone() is None:
                session.clear()
                return auth_error("AUTH_REQUIRED", "账号不存在，请重新登录", 401)

            cursor.execute("""
                INSERT INTO item (
                    seller_id, category_id, title, description,
                    price, original_price, item_condition,
                    status, university_id, district_id
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'available', %s, %s)
            """, (
                user_id, ids["category_id"], title, description,
                amounts["price"], amounts["original_price"], condition,
                ids["university_id"], ids["district_id"]
            ))
            item_id = cursor.lastrowid
            for order, url in enumerate(images):
                cursor.execute(
                    "INSERT INTO item_image (item_id, image_url, sort_order) VALUES (%s, %s, %s)",
                    (item_id, url, order)
                )

        connection.commit()

        return jsonify({
            "success": True,
            "data": {
                "item_id": item_id,
                "seller_id": user_id,
                "title": title,
                "price": format(amounts["price"], ".2f"),
                "status": "available"
            }
        }), 201
    except pymysql.IntegrityError as error:
        connection.rollback()
        if error.args[0] == 1452:
            return auth_error(
                "INVALID_REFERENCE", "用户、分类、大学或地区不存在", 400
            )
        raise
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()



@app.get("/api/me/items")
def get_my_items():
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    try:
        page, size = pagination()
    except ValueError as error:
        return auth_error("INVALID_PARAMETER", str(error), 400)

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT user_id FROM `user` WHERE user_id = %s",
                (user_id,)
            )
            if cursor.fetchone() is None:
                session.clear()
                return auth_error("AUTH_REQUIRED", "请重新登录", 401)

            cursor.execute("""
                SELECT i.item_id, i.seller_id, i.title,
                       i.price, i.item_condition, i.status,
                       i.category_id, c.category_name,
                       i.created_at, i.updated_at,
                       (
                           SELECT COUNT(*)
                           FROM message AS m
                           WHERE m.item_id = i.item_id
                       ) AS message_count
                FROM item AS i
                JOIN category AS c ON i.category_id = c.category_id
                WHERE i.seller_id = %s
                ORDER BY i.created_at DESC, i.item_id DESC LIMIT %s OFFSET %s
            """, (user_id, size, (page - 1) * size))
            items = cursor.fetchall()

        for item in items:
            item["price"] = format(item["price"], ".2f")
            for field in ("created_at", "updated_at"):
                if item[field] is not None:
                    item[field] = item[field].isoformat()

        return jsonify({"success": True, "data": items})
    finally:
        connection.close()



@app.patch("/api/items/<int:item_id>/status")
def update_item_status(item_id):
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return auth_error("INVALID_INPUT", "请提交 JSON 对象", 400)

    target_status = data.get("status")
    if target_status not in ("available", "removed"):
        return auth_error(
            "INVALID_STATUS",
            "此接口目前支持 available（上架）和 removed（下架）",
            400
        )

    connection = get_connection()
    try:
        connection.begin()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT item_id, seller_id, status
                FROM item
                WHERE item_id = %s
                FOR UPDATE
            """, (item_id,))
            item = cursor.fetchone()

            if item is None:
                connection.rollback()
                return auth_error("ITEM_NOT_FOUND", "商品不存在", 404)

            if item["seller_id"] != user_id:
                connection.rollback()
                return auth_error(
                    "FORBIDDEN", "只能修改自己发布的商品", 403
                )

            if item["status"] not in ("available", "removed"):
                connection.rollback()
                return auth_error(
                    "STATUS_CONFLICT",
                    "商品已预订或已售出，需要通过交易流程处理",
                    409
                )

            cursor.execute("""
                SELECT status
                FROM `transaction`
                WHERE item_id = %s
                FOR UPDATE
            """, (item_id,))
            transaction = cursor.fetchone()

            if transaction and transaction["status"] != "cancelled":
                connection.rollback()
                return auth_error(
                    "STATUS_CONFLICT",
                    "商品存在未取消的交易，不能直接上架或下架",
                    409
                )

            cursor.execute("""
                UPDATE item
                SET status = %s
                WHERE item_id = %s
            """, (target_status, item_id))

        connection.commit()
        return jsonify({
            "success": True,
            "data": {
                "item_id": item_id,
                "status": target_status
            }
        })
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()



@app.get("/api/items/<int:item_id>/messages")
def get_item_messages(item_id):
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    try:
        page, size = pagination()
    except ValueError as error:
        return auth_error("INVALID_PARAMETER", str(error), 400)

    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT seller_id FROM item WHERE item_id = %s",
                (item_id,)
            )
            item = cursor.fetchone()
            if item is None:
                return auth_error("ITEM_NOT_FOUND", "商品不存在", 404)

            sql = """
                SELECT m.message_id, m.item_id,
                       m.sender_id, m.receiver_id,
                       m.content, m.is_read, m.created_at,
                       u.nickname AS sender_name
                FROM message AS m
                JOIN `user` AS u ON m.sender_id = u.user_id
                WHERE m.item_id = %s
            """
            params = [item_id]

            if item["seller_id"] != user_id:
                sql += " AND (m.sender_id = %s OR m.receiver_id = %s)"
                params.extend([user_id, user_id])

            sql += " ORDER BY m.created_at DESC, m.message_id DESC LIMIT %s OFFSET %s"
            params.extend([size, (page - 1) * size])
            cursor.execute(sql, params)
            messages = cursor.fetchall()

        for message in messages:
            message["created_at"] = message["created_at"].isoformat()
            message["is_read"] = bool(message["is_read"])

        return jsonify({"success": True, "data": messages})
    finally:
        connection.close()


@app.post("/api/items/<int:item_id>/messages")
def send_item_message(item_id):
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return auth_error("INVALID_INPUT", "请提交 JSON 对象", 400)

    content = data.get("content")
    if not isinstance(content, str) or not 1 <= len(content.strip()) <= 2000:
        return auth_error("INVALID_INPUT", "留言必须为 1 至 2000 个字符", 400)
    content = content.strip()

    connection = get_connection()
    try:
        connection.begin()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT seller_id, status
                FROM item WHERE item_id = %s
                FOR UPDATE
            """, (item_id,))
            item = cursor.fetchone()

            if item is None:
                connection.rollback()
                return auth_error("ITEM_NOT_FOUND", "商品不存在", 404)

            if item["status"] not in ("available", "reserved"):
                connection.rollback()
                return auth_error(
                    "STATUS_CONFLICT", "该商品当前不接受新留言", 409
                )

            cursor.execute(
                "SELECT user_id FROM `user` WHERE user_id = %s",
                (user_id,)
            )
            if cursor.fetchone() is None:
                connection.rollback()
                session.clear()
                return auth_error("AUTH_REQUIRED", "请重新登录", 401)

            if user_id != item["seller_id"]:
                # 买家留言，接收者固定为该商品的卖家。
                receiver_id = item["seller_id"]
            else:
                # 卖家回复时，必须指定已经向自己留言的买家。
                receiver_id = data.get("receiver_id")
                if (
                    type(receiver_id) is not int
                    or not 1 <= receiver_id <= 2147483647
                    or receiver_id == user_id
                ):
                    connection.rollback()
                    return auth_error(
                        "INVALID_INPUT", "请指定有效的买家 receiver_id", 400
                    )

                cursor.execute("""
                    SELECT message_id FROM message
                    WHERE item_id = %s
                      AND sender_id = %s
                      AND receiver_id = %s
                    LIMIT 1
                """, (item_id, receiver_id, user_id))

                if cursor.fetchone() is None:
                    connection.rollback()
                    return auth_error(
                        "FORBIDDEN", "只能回复已向你咨询此商品的买家", 403
                    )

            cursor.execute("""
                INSERT INTO message
                    (item_id, sender_id, receiver_id, content)
                VALUES (%s, %s, %s, %s)
            """, (item_id, user_id, receiver_id, content))
            message_id = cursor.lastrowid

        connection.commit()
        return jsonify({
            "success": True,
            "data": {
                "message_id": message_id,
                "item_id": item_id,
                "sender_id": user_id,
                "receiver_id": receiver_id,
                "content": content
            }
        }), 201
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()



@app.post("/api/items/<int:item_id>/reservation")
def reserve_item(item_id):
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return auth_error("INVALID_INPUT", "请提交 JSON 对象", 400)

    buyer_id = data.get("buyer_id")
    if type(buyer_id) is not int or not 1 <= buyer_id <= 2147483647:
        return auth_error("INVALID_INPUT", "buyer_id 必须是有效编号", 400)

    connection = get_connection()
    try:
        connection.begin()
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT item_id, seller_id, price, status
                FROM item WHERE item_id = %s
                FOR UPDATE
            """, (item_id,))
            item = cursor.fetchone()

            if item is None:
                connection.rollback()
                return auth_error("ITEM_NOT_FOUND", "商品不存在", 404)

            if item["seller_id"] != user_id:
                connection.rollback()
                return auth_error("FORBIDDEN", "只有卖家可以确认预订", 403)

            if buyer_id == user_id:
                connection.rollback()
                return auth_error("INVALID_INPUT", "不能将商品预订给自己", 400)

            if item["status"] != "available":
                connection.rollback()
                return auth_error("STATUS_CONFLICT", "商品当前不在售", 409)

            cursor.execute(
                "SELECT user_id FROM `user` WHERE user_id = %s",
                (buyer_id,)
            )
            if cursor.fetchone() is None:
                connection.rollback()
                return auth_error("INVALID_REFERENCE", "买家不存在", 400)

            cursor.execute("""
                SELECT transaction_id, status
                FROM `transaction`
                WHERE item_id = %s
                FOR UPDATE
            """, (item_id,))
            transaction = cursor.fetchone()

            if transaction and transaction["status"] != "cancelled":
                connection.rollback()
                return auth_error(
                    "STATUS_CONFLICT", "商品已经存在未取消的交易", 409
                )

            # 现有结构限定每件商品只有一条交易记录。
            # 已取消后再次预订时，更新原记录。
            if transaction:
                transaction_id = transaction["transaction_id"]
                cursor.execute("""
                    UPDATE `transaction`
                    SET buyer_id = %s, seller_id = %s,
                        agreed_price = %s, status = 'reserved',
                        created_at = CURRENT_TIMESTAMP,
                        completed_at = NULL
                    WHERE transaction_id = %s
                """, (buyer_id, user_id, item["price"], transaction_id))
            else:
                cursor.execute("""
                    INSERT INTO `transaction`
                        (item_id, buyer_id, seller_id, agreed_price, status)
                    VALUES (%s, %s, %s, %s, 'reserved')
                """, (item_id, buyer_id, user_id, item["price"]))
                transaction_id = cursor.lastrowid

            cursor.execute("""
                UPDATE item SET status = 'reserved'
                WHERE item_id = %s
            """, (item_id,))

        connection.commit()
        return jsonify({
            "success": True,
            "data": {
                "transaction_id": transaction_id,
                "item_id": item_id,
                "buyer_id": buyer_id,
                "seller_id": user_id,
                "agreed_price": format(item["price"], ".2f"),
                "transaction_status": "reserved",
                "item_status": "reserved"
            }
        })
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()



@app.patch("/api/transactions/<int:transaction_id>/status")
def update_transaction_status(transaction_id):
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return auth_error("INVALID_INPUT", "请提交 JSON 对象", 400)
    target = data.get("status")
    if target not in ("completed", "cancelled"):
        return auth_error("INVALID_STATUS", "状态必须是 completed 或 cancelled", 400)
    connection = get_connection()
    try:
        connection.begin()
        with connection.cursor() as cursor:
            cursor.execute("SELECT item_id FROM `transaction` WHERE transaction_id = %s", (transaction_id,))
            reference = cursor.fetchone()
            if reference is None:
                connection.rollback()
                return auth_error("TRANSACTION_NOT_FOUND", "交易不存在", 404)
            item_id = reference["item_id"]
            # All transaction-changing routes lock item first, then transaction.
            cursor.execute("SELECT seller_id, status FROM item WHERE item_id = %s FOR UPDATE", (item_id,))
            item = cursor.fetchone()
            cursor.execute("""
                SELECT item_id, seller_id, buyer_id, status FROM `transaction`
                WHERE transaction_id = %s FOR UPDATE
            """, (transaction_id,))
            trade = cursor.fetchone()
            if item is None or trade is None:
                connection.rollback()
                return auth_error("TRANSACTION_NOT_FOUND", "商品或交易不存在", 404)
            if item["seller_id"] != user_id or trade["seller_id"] != user_id:
                connection.rollback()
                return auth_error("FORBIDDEN", "只有卖家可以取消预订或确认成交", 403)
            if trade["item_id"] != item_id or trade["status"] not in ("pending", "reserved") or item["status"] != "reserved":
                connection.rollback()
                return auth_error("STATUS_CONFLICT", "当前交易或商品状态不允许此操作", 409)
            item_status = "sold" if target == "completed" else "available"
            cursor.execute("""
                UPDATE `transaction`
                SET status = %s, completed_at = CASE
                    WHEN %s = 'completed' THEN CURRENT_TIMESTAMP ELSE NULL END
                WHERE transaction_id = %s
            """, (target, target, transaction_id))
            cursor.execute("UPDATE item SET status = %s WHERE item_id = %s", (item_status, item_id))
        connection.commit()
        return jsonify({"success": True, "data": {
            "transaction_id": transaction_id, "item_id": item_id,
            "transaction_status": target, "item_status": item_status
        }})
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


@app.get("/api/me/transactions")
def get_my_transactions():
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)
    try:
        page, size = pagination()
    except ValueError as error:
        return auth_error("INVALID_PARAMETER", str(error), 400)
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT t.transaction_id, t.item_id, t.buyer_id, t.seller_id,
                       t.agreed_price, t.status AS transaction_status,
                       t.created_at, t.completed_at, i.title, i.status AS item_status
                FROM `transaction` AS t JOIN item AS i ON t.item_id = i.item_id
                WHERE t.buyer_id = %s OR t.seller_id = %s
                ORDER BY t.created_at DESC, t.transaction_id DESC
                LIMIT %s OFFSET %s
            """, (user_id, user_id, size, (page - 1) * size))
            trades = cursor.fetchall()
        for trade in trades:
            trade["agreed_price"] = format(trade["agreed_price"], ".2f")
            for field in ("created_at", "completed_at"):
                if trade[field] is not None:
                    trade[field] = trade[field].isoformat()
        return jsonify({"success": True, "data": trades})
    finally:
        connection.close()


@app.patch("/api/messages/<int:message_id>/read")
def mark_message_read(message_id):
    user_id = session.get("user_id")
    if user_id is None:
        return auth_error("AUTH_REQUIRED", "请先登录", 401)
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT receiver_id FROM message WHERE message_id = %s", (message_id,))
            message = cursor.fetchone()
            if message is None:
                return auth_error("MESSAGE_NOT_FOUND", "留言不存在", 404)
            if message["receiver_id"] != user_id:
                return auth_error("FORBIDDEN", "只有接收者可以标记已读", 403)
            cursor.execute("UPDATE message SET is_read = 1 WHERE message_id = %s AND receiver_id = %s", (message_id, user_id))
        connection.commit()
        return jsonify({"success": True, "data": {"message_id": message_id, "is_read": True}})
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    if DB_PASSWORD is None:
        DB_PASSWORD = getpass.getpass("请输入 MySQL 密码（输入时不显示）：")
    app.run(host=SETTINGS.get("APP_HOST", "127.0.0.1"),
            port=int(SETTINGS.get("APP_PORT", "5001")), debug=False)
