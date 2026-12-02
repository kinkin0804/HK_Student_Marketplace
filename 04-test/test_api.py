#!/usr/bin/env python
# coding: utf-8

# In[ ]:


import requests
import time

BASE_URL = "http://127.0.0.1:8000"
sess = requests.Session()

def assert_equal(actual, expect, case_name):
    try:
        assert actual == expect
        print(f"✅ [PASS] {case_name}")
    except AssertionError:
        print(f"❌ [FAIL] {case_name} | expect: {expect}, actual: {actual}")

user_seller = {
    "username": "seller01",
    "password": "123456"
}
user_buyerA = {
    "username": "buyerA",
    "password": "123456"
}
user_buyerB = {
    "username": "buyerB",
    "password": "123456"
}


# In[ ]:


def test_register():
    for u in [user_seller, user_buyerA, user_buyerB]:
        resp = sess.post(f"{BASE_URL}/register", json=u)
        # 200=成功；400=账号已存在
        if resp.status_code in (200, 400):
            print(f"✅ [PASS] 注册用户 {u['username']}")
        else:
            print(f"❌ [FAIL] 注册用户 {u['username']}, code:{resp.status_code}")

def test_login(user_info):
    resp = sess.post(f"{BASE_URL}/login", json=user_info)
    if resp.status_code == 200:
        print(f"✅ [PASS] 登录 {user_info['username']}")
        return resp.json()
    else:
        print(f"❌ [FAIL] 登录 {user_info['username']}")
        return None


# In[ ]:


def test_goods_crud():
    sess.post(f"{BASE_URL}/login", json=user_seller)
    new_item = {
        "title": "CityU textbook",
        "category": "Book",
        "price": 150,
        "description": "DSC5003 textbook, good condition"
    }
    resp_publish = sess.post(f"{BASE_URL}/goods", json=new_item)
    assert_equal(resp_publish.status_code, 200, "卖家发布商品")
    item_id = resp_publish.json()["id"]

    resp_list = sess.get(f"{BASE_URL}/goods")
    assert_equal(resp_list.status_code, 200, "获取商品列表")

    resp_filter = sess.get(f"{BASE_URL}/goods?category=Book")
    assert_equal(resp_filter.status_code, 200, "按分类筛选商品")

    resp_search = sess.get(f"{BASE_URL}/goods?keyword=textbook")
    assert_equal(resp_search.status_code, 200, "关键词搜索商品")

    return item_id


# In[ ]:


def test_delist_relist(item_id):
    resp_delist = sess.post(f"{BASE_URL}/goods/{item_id}/delist")
    assert_equal(resp_delist.status_code, 200, "商品下架 delist")
    resp_relist = sess.post(f"{BASE_URL}/goods/{item_id}/relist")
    assert_equal(resp_relist.status_code, 200, "商品重新上架 relist")


# In[ ]:


def test_message_permission(item_id):
    sess.post(f"{BASE_URL}/login", json=user_buyerA)
    sess.post(f"{BASE_URL}/goods/{item_id}/message", json={"content":"Is this book still available?"})

    sess.post(f"{BASE_URL}/login", json=user_buyerB)
    sess.post(f"{BASE_URL}/goods/{item_id}/message", json={"content":"Can you discount?"})

    sess.post(f"{BASE_URL}/login", json=user_buyerA)
    msg_a = sess.get(f"{BASE_URL}/goods/{item_id}/message").json()
    has_b_msg = any(m["sender"] == "buyerB" for m in msg_a)
    assert_equal(has_b_msg, False, "买家A看不到买家B留言")

    sess.post(f"{BASE_URL}/login", json=user_seller)
    msg_seller = sess.get(f"{BASE_URL}/goods/{item_id}/message").json()
    has_a = any(m["sender"] == "buyerA" for m in msg_seller)
    has_b = any(m["sender"] == "buyerB" for m in msg_seller)
    assert_equal(has_a and has_b, True, "卖家可以看到所有买家留言")


# In[ ]:


def test_reserve_flow(item_id):
    sess.post(f"{BASE_URL}/login", json=user_seller)
    resp_reserve = sess.post(f"{BASE_URL}/goods/{item_id}/reserve", json={"target_user":"buyerA"})
    assert_equal(resp_reserve.status_code, 200, "商品预留指定买家A")

    sess.post(f"{BASE_URL}/login", json=user_buyerB)
    resp_check = sess.get(f"{BASE_URL}/goods/{item_id}")
    assert_equal(resp_check.status_code, 404, "预留后，买家B无法访问商品详情")
    resp_search_b = sess.get(f"{BASE_URL}/goods?keyword=CityU textbook")
    items_b = resp_search_b.json()
    find_item = any(i["id"] == item_id for i in items_b)
    assert_equal(find_item, False, "预留后，买家B搜索不到商品")

    resp_wrong_delist = sess.post(f"{BASE_URL}/login", json=user_seller)
    resp_wrong_delist = sess.post(f"{BASE_URL}/goods/{item_id}/delist")
    assert_equal(resp_wrong_delist.status_code, 400, "预留状态直接下架：拦截失败操作")

    resp_cancel_reserve = sess.post(f"{BASE_URL}/goods/{item_id}/cancel_reserve")
    assert_equal(resp_cancel_reserve.status_code, 200, "取消预留")
    resp_delist_after = sess.post(f"{BASE_URL}/goods/{item_id}/delist")
    assert_equal(resp_delist_after.status_code, 200, "取消预留后成功下架")


# In[ ]:


def test_transaction_close(item_id):
    sess.post(f"{BASE_URL}/login", json=user_seller)
    sess.post(f"{BASE_URL}/goods/{item_id}/relist")
    sess.post(f"{BASE_URL}/goods/{item_id}/reserve", json={"target_user":"buyerA"})
    resp_confirm_sale = sess.post(f"{BASE_URL}/goods/{item_id}/confirm_sale")
    assert_equal(resp_confirm_sale.status_code, 200, "确认成交，交易闭环")


# In[ ]:


if __name__ == "__main__":
    test_register()
    item_id = test_goods_crud()
    test_delist_relist(item_id)
    test_message_permission(item_id)
    test_reserve_flow(item_id)
    test_transaction_close(item_id)
    print("\n===== 全部测试执行结束 =====")


# In[ ]:




