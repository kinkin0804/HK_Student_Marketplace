# DSC5003 后端交接说明

项目：香港研究生二手物品流转平台，Track 1。此文件夹为 B 的后端模块，沿用 A 提供的 MySQL 表结构，不需要重新建表或重新导入模拟数据。

## 你现在怎么操作

1. 保持原来的 Flask 已停止。先在原 `5003_backend` 文件夹中把 `app.py` 改名为 `app_old.py.bak`。
2. 将本文件夹中的文件复制到桌面的 `5003_backend` 文件夹。不要删除原 `.env` 和 `.venv`；本包不包含真实密钥、密码或登录 Cookie。
3. 在第一个终端执行：

```bash
cd ~/Desktop/5003_backend
source .venv/bin/activate
python app.py
```

输入已经设置好的 MySQL 密码。保持服务运行。

4. 在第二个终端执行一次集中检查：

```bash
cd ~/Desktop/5003_backend
.venv/bin/python smoke_check.py
```

成功会显示 `ALL 46 HTTP checks passed`。如果失败，保留错误输出供排查，不需要自己逐条测试。脚本会创建三个随机命名的测试账号、一件最终标为已售出的测试商品、两条留言及一条交易；不重建数据库，不修改已有用户或已有商品。重复运行会新增一组测试记录。

之前的 301 号商品和 83 号交易不会被集中检查修改，它们保持原先的预订状态。需要演示时，可由原卖家从“我的交易”取得交易编号，调用取消或成交接口。

## 新电脑运行

需要 MySQL 8.4、Python 3.10 或以上。推荐组内沿用已经测试的 Python 3.13。首次环境安装：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

首次启动自动生成 `.env` 中的会话密钥。数据库密码默认只在启动时输入，不保存到代码中。`.env.example` 仅为可选配置说明；不要把它直接当成含真实配置的文件上传。

新数据库由 A 初始化：先执行 `01_schema.sql`，再执行 `02_mock_data.sql`。已有数据库不需要重复执行。`01_schema.sql` 会删除同名库。`03_indexes_queries.sql` 包含示例数据修改语句，不能整份作为后端初始化脚本执行；索引评估由 A/D 负责。

## 与前端 C 交接

接口清单见 `API.md`，返回格式沿用 `success/data/error`。金额返回两位小数字符串；日期使用 ISO 格式，不附时区，沿用 MySQL 当前配置的时间。

最简单的本地联调方式：C 将自己的 HTML/CSS/JS 放在本项目的 `static` 文件夹，访问 `http://127.0.0.1:5001/static/index.html`。前端请求使用 `/api/...`，不直接双击 HTML 文件。后端不提供新的前端页面。

```javascript
const response = await fetch('/api/auth/login', {
  method: 'POST',
  credentials: 'include',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({username, password})
});
const result = await response.json();
if (!response.ok) {
  // 将 result.error.message 显示在页面中。
}
```

如果 C 必须使用独立端口，在 `.env` 添加对应 `CLIENT_ORIGINS`，例如 `CLIENT_ORIGINS=http://127.0.0.1:5500`，然后重启。浏览器前端和 API 统一使用 `127.0.0.1`，不要混用 `localhost`。前端所有需要登录的请求均设置 `credentials: 'include'`。本地 HTTP 使用 `COOKIE_SECURE=0`，HTTPS 部署时使用 `COOKIE_SECURE=1`。当前交付用于本地课程演示，默认只监听本机。

页面输出用户文本请使用 `textContent`，不要把商品描述、昵称、留言直接交给 `innerHTML`。Cookie 与 Session 的服务器密钥必须由运行者自己保存。

## 状态操作约定

- 卖家可以将 available 与 removed 相互切换。
- 卖家选定 buyer_id 后确认预订，available → reserved，同时写交易记录。
- 卖家取消预订：交易 cancelled，商品 available。
- 卖家确认成交：交易 completed，商品 sold，设置 completed_at。
- sold 不允许重新上架；reserved 不能直接下架，要先取消预订。
- agreed_price 当前采用商品标价，不实现在线支付或议价订单。
- A 的唯一约束规定一件商品仅一条交易记录。取消后再次预订会更新原记录和发起时间，因此不保存多次取消的完整历史。需要历史记录时应先由 A 调整 Schema。

## 模块边界与剩余组内工作

B 交付：后端代码、接口文档、运行说明、后端报告草稿、后端演示提纲、集中功能检查脚本。

C 仍需连接其真实页面；D 仍需在实际 MySQL 上完成完整功能、并发和索引性能评估。B 与 C/D 共同修复联调发现的问题。报告草稿不包含未经测量的性能数字。数据库设计、模拟数据和索引由 A 负责；收藏、支付、文件上传和即时聊天不在此后端核心交付范围。图片支持保存 http/https URL，未提供本地图片上传服务。

## 验证情况

见 `VERIFICATION.md`。集中脚本可由 D 继续使用，但它只做功能检查，不代表压力测试或性能评估。本机实际 MySQL 的 46 项集中功能检查已于 2026-11-19 全部通过，测试商品编号 302、交易编号 84。可以把本包交给 C/D 进行前端联调及完整评估。

## 参考资料

- Flask 配置：https://flask.palletsprojects.com/en/stable/config/
- Flask 安全说明：https://flask.palletsprojects.com/en/stable/web-security/
- PyMySQL 连接与事务：https://pymysql.readthedocs.io/en/latest/modules/connections.html
