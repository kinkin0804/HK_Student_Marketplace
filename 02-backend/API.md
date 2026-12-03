# Backend API — C/D 交接用

Base URL: `http://127.0.0.1:5001`。JSON 请求使用 `Content-Type: application/json`。认证采用 Flask Session Cookie；浏览器 `fetch` 设置 `credentials: 'include'`。密码哈希从不返回。接口编号均采用 A 的原字段名；新增的展示字段和分页字段在下文说明。

## 通用格式

成功：`{"success":true,"data":...}`。

错误：`{"success":false,"error":{"code":"FORBIDDEN","message":"只能修改自己发布的商品"}}`。

HTTP：200 查询/操作成功，201 新用户/商品/留言创建成功，400 输入错误，401 未登录或登录失败，403 无权限，404 不存在，409 重复或状态冲突，413 请求超过 128 KiB，503 数据库连接错误。未预期的服务器错误返回 JSON 500，详细错误留在服务器日志。

金额以两位小数字符串返回，例如 `"80.00"`。金额输入可为 JSON 数字或字符串，推荐字符串，必须非负、至多两位小数、最大 99999999.99。可空字段返回 `null`；没有记录时返回 `[]`。日期为 ISO 字符串，沿用数据库时区，不添加 UTC 标识。

## 接口总表

| 方法 | 地址 | 登录 | 用途 |
|---|---|---|---|
| POST | `/api/auth/register` | 否 | 注册 |
| POST | `/api/auth/login` | 否 | 登录并设置 Session Cookie |
| GET | `/api/auth/me` | 是 | 当前用户 |
| POST | `/api/auth/logout` | 否 | 清除 Session |
| GET | `/api/options` | 否 | 大学、地区、分类字典 |
| GET | `/api/items` | 否 | 在售商品、多条件搜索和分页 |
| GET | `/api/items/<item_id>` | 否 | 未下架商品详情 |
| POST | `/api/items` | 是 | 发布商品 |
| GET | `/api/me/items` | 是 | 当前卖家的商品，包含下架/已售 |
| PATCH | `/api/items/<item_id>/status` | 卖家 | 上架/下架 |
| GET | `/api/items/<item_id>/messages` | 是 | 可见留言 |
| POST | `/api/items/<item_id>/messages` | 是 | 询价/卖家回复 |
| PATCH | `/api/messages/<message_id>/read` | 接收者 | 标记已读 |
| POST | `/api/items/<item_id>/reservation` | 卖家 | 确认预订给指定买家 |
| GET | `/api/me/transactions` | 是 | 当前用户参与的交易 |
| PATCH | `/api/transactions/<transaction_id>/status` | 卖家 | 取消预订/确认成交 |

## 1. 注册与登录

注册 POST 请求：

```json
{"username":"new_student","password":"DemoPass2026!","email":"new_student@example.hk","nickname":"测试同学","university_id":5,"district_id":6}
```

username 必填，去除首尾空格后 1–50 字符；email 必填，至多 100 字符且检查基本邮箱格式；password 为 8–128 字符；nickname 可省略或为空字符串，至多 50 字符；university_id/district_id 可省略或为 null，非空时必须为存在的整型 ID。邮箱格式检查不等于验证研究生身份，当前无邮件认证。role 固定 student，传入其他角色不会生效。重复用户名/邮箱返回 USER_EXISTS / 409。201 的 data 包含 user_id、username、nickname、university_id、district_id、role，不自动登录。

登录 POST 请求：

```json
{"username":"new_student","password":"DemoPass2026!"}
```

200 的 data 包含 user_id、username、nickname、role。错误密码/不存在用户均返回 INVALID_CREDENTIALS / 401。A 的模拟账号 `student0010` 对应密码 `password123student0010`，不是所有模拟账号都使用同一个固定密码。旧 SHA-256 密码首次成功登录后升级为 Werkzeug 哈希。

GET me 的 data 含 user_id、username、nickname、role、university_id、district_id。POST logout 无必填请求体，返回 data.message。不同浏览器和 curl Cookie 文件的登录状态相互独立。

## 2. 字典

GET `/api/options` 返回 data.universities、data.districts、data.categories 三个数组。大学含 university_id/university_name/abbr；地区含 district_id/district_name/region；分类含 category_id/category_name/parent_id。parent_id 为 null 是一级分类。

## 3. 商品列表

可选 query 参数：

| 参数 | 说明 |
|---|---|
| keyword | 标题或描述 LIKE 模糊搜索，最多 100 字符；`%` 和 `_` 保留 SQL LIKE 通配含义 |
| category_id | 分类编号；一级分类同时包含其直接子分类，适配当前两级分类 |
| university_id | 商品交易大学编号，不是卖家所属大学 |
| district_id | 商品交易地区编号 |
| min_price / max_price | 含边界的价格筛选，最低不得高于最高 |
| sort | newest（默认）、price_asc、price_desc |
| page | 默认 1，范围 1–1000000 |
| page_size | 默认 20，范围 1–100 |

示例：`/api/items?keyword=MacBook&category_id=1&min_price=1000&max_price=4000&page=1&page_size=10&sort=price_asc`。

仅返回 available。data 是数组，每件含 item_id、seller_id、category_id、title、price、item_condition、status、university_id、district_id、category_name、trading_university、district_name。顶层额外含 meta：page、page_size、total、total_pages。空结果 total_pages 为 0，超出最后一页返回空数组。

## 4. 商品详情

data 除商品列表字段外含 description、original_price、view_count、created_at、updated_at、seller_name、images。images 是 image_id/image_url/sort_order 对象数组。详情返回 reserved、sold 商品，下架 removed 或不存在返回 ITEM_NOT_FOUND / 404。view_count 读取已有值，本版不自动增加浏览次数。

## 5. 发布商品

POST 请求示例：

```json
{"title":"数据库教材","description":"保存良好，可面交。","price":"80.00","original_price":null,"item_condition":"良好","category_id":6,"university_id":5,"district_id":6,"images":[]}
```

title 必填，trim 后 1–100 字符；price、category_id 必填。description 可省略，UTF-8 编码长度最多 60000 字节。item_condition 默认为 良好，只支持 全新/几乎全新/良好/一般/较差。original_price、university_id、district_id 可省略或 null。images 可省略，最多 8 个 http/https URL 字符串，每个最多 255 字符；不提供图片文件上传。

seller_id 来自登录身份，初始 status 固定 available。前端传入 seller_id/status 不改变这两项。201 的 data 含 item_id、seller_id、title、price、status。商品和图片记录一并提交。

## 6. 我的商品与上架/下架

GET `/api/me/items?page=1&page_size=20`：仅查询当前用户，包含所有商品状态。data 数组含 item_id、seller_id、title、price、item_condition、status、category_id、category_name、created_at、updated_at、message_count（该商品全部留言数）。支持 page/page_size，暂不返回 total；可用本页条数判断是否继续尝试下一页。

PATCH 商品状态请求：`{"status":"removed"}` 或 `{"status":"available"}`。只有商品所有者可操作。reserved/sold 或存在未取消交易时返回 STATUS_CONFLICT / 409，不能通过这个接口绕过交易流程。data 含 item_id/status。

## 7. 留言与回复

GET `/api/items/<item_id>/messages?page=1&page_size=20` 按时间、编号倒序。卖家看到该商品全部留言；其他用户只看到 sender_id 或 receiver_id 等于自己的记录。无自己参与的留言时为空数组。data 每条含 message_id、item_id、sender_id、receiver_id、content、is_read（布尔值）、created_at、sender_name。支持 page/page_size，不返回 total。已下架或售出的历史留言仍可查询。

买家 POST：`{"content":"请问还在吗？"}`，接收者由后端设为卖家。卖家回复 POST：`{"receiver_id":101,"content":"还在，明天可以交易。"}`。卖家只可回复已向自己咨询此商品的买家。content trim 后 1–2000 字符。商品必须 available/reserved。201 data 含 message_id、item_id、sender_id、receiver_id、content。

PATCH `/api/messages/<message_id>/read` 无必填请求体。只有 receiver_id 对应用户可操作，返回 message_id/is_read。查询本身不自动标记已读。

## 8. 预订与交易状态

卖家 POST `/api/items/<item_id>/reservation`：`{"buyer_id":10}`。买家必须存在且不能是卖家本人。商品须 available，不能已有未取消交易。约定价格取商品标价。data 包含 transaction_id、item_id、buyer_id、seller_id、agreed_price、transaction_status=reserved、item_status=reserved。

当前这是卖家确认预订，不是买家自行下单。前端应让卖家选择买家，例如从咨询该商品的留言中选取 sender_id；本版本不强制买家一定先发过留言。

GET `/api/me/transactions?page=1&page_size=20` 返回当前用户作为买家或卖家参与的记录，data 含 transaction_id、item_id、buyer_id、seller_id、agreed_price、transaction_status、item_status、title、created_at、completed_at。按时间、编号倒序，不返回 total。

PATCH `/api/transactions/<transaction_id>/status`：

```json
{"status":"cancelled"}
```

或：

```json
{"status":"completed"}
```

仅卖家可操作。交易需 pending/reserved，商品需 reserved。取消后商品 available、completed_at 为 null；成交后商品 sold 并设置 completed_at。返回 transaction_id、item_id、transaction_status、item_status。不允许撤销已完成交易；重复操作返回 409。

事务写入统一先锁商品、再锁交易记录，更新失败 rollback。每件商品最多一条交易记录，取消后再次预订更新同一 transaction_id，覆盖旧买家/金额/发起时间，不保留多次尝试历史。前端每次操作后应重新查询当前状态。
