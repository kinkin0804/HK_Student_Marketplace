"""Concentrated HTTP check. Starts no server and never resets the database.
Run: python smoke_check.py [http://127.0.0.1:5001]
Creates three unique test users, one item, messages and one transaction.
"""
import http.cookiejar
import json
import sys
import uuid
import urllib.error
import urllib.request


def run(base):
    base = base.rstrip('/')
    passed = 0

    def client():
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(who, method, path, payload=None, expected=200):
        nonlocal passed
        data = None if payload is None else json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(base + path, data=data, method=method,
                                     headers={'Content-Type': 'application/json'})
        try:
            response = who.open(req, timeout=25)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            status = response.status
            body = json.load(response)
        assert status == expected, f'{method} {path}: expected {expected}, got {status}: {body}'
        assert body['success'] == (status < 400), body
        passed += 1
        print(f'PASS {passed:02d}  {method} {path}  [{status}]')
        return body

    seller, buyer, outsider = client(), client(), client()
    opts = call(outsider, 'GET', '/api/options')['data']
    category = next(c['category_id'] for c in opts['categories'] if c['parent_id'] is not None)
    parent = next(c['parent_id'] for c in opts['categories'] if c['category_id'] == category)
    university = opts['universities'][0]['university_id']
    district = opts['districts'][0]['district_id']
    token = uuid.uuid4().hex[:12]
    password = 'LocalDemo2026!'
    accounts = []
    for label, who in [('seller', seller), ('buyer', buyer), ('outsider', outsider)]:
        payload = {'username': f'check_{label}_{token}', 'email': f'{label}_{token}@example.hk',
                   'password': password, 'nickname': f'检查用户_{label}',
                   'university_id': university, 'district_id': district}
        user = call(who, 'POST', '/api/auth/register', payload, 201)['data']
        assert 'password_hash' not in user
        accounts.append((payload, user))
    call(seller, 'POST', '/api/auth/register', accounts[0][0], 409)
    call(seller, 'POST', '/api/auth/login', {'username': accounts[0][0]['username'], 'password': 'wrong'}, 401)
    call(seller, 'GET', '/api/auth/me', expected=401)
    for who, (payload, user) in zip((seller, buyer, outsider), accounts):
        login = call(who, 'POST', '/api/auth/login', {'username': payload['username'], 'password': password})['data']
        assert login['user_id'] == user['user_id']
    call(seller, 'GET', '/api/auth/me')
    call(seller, 'GET', '/api/items?category_id=abc', expected=400)
    call(seller, 'GET', '/api/items?min_price=100&max_price=1', expected=400)
    call(seller, 'GET', '/api/items?page_size=101', expected=400)
    call(seller, 'GET', '/api/items/2147483648', expected=404)
    call(seller, 'POST', '/api/items', {'title': '无效价格', 'category_id': category, 'price': 'NaN'}, 400)
    item = call(seller, 'POST', '/api/items', {
        'title': f'集中检查教材_{token}', 'description': '中文显示与功能联调检查',
        'price': '80.00', 'category_id': category, 'university_id': university,
        'district_id': district, 'item_condition': '良好',
        'images': ['https://example.com/demo.jpg'], 'seller_id': accounts[1][1]['user_id']
    }, 201)['data']
    iid = item['item_id']
    assert item['seller_id'] == accounts[0][1]['user_id']
    detail = call(seller, 'GET', f'/api/items/{iid}')['data']
    assert detail['description'] == '中文显示与功能联调检查'
    assert detail['price'] == '80.00' and len(detail['images']) == 1
    results = call(seller, 'GET', f'/api/items?keyword={token}&category_id={parent}&min_price=80&max_price=80&page_size=1')
    assert results['meta']['total'] == 1 and results['data'][0]['item_id'] == iid
    mine = call(seller, 'GET', '/api/me/items')['data']
    assert any(i['item_id'] == iid for i in mine)
    call(buyer, 'PATCH', f'/api/items/{iid}/status', {'status': 'removed'}, 403)
    call(seller, 'PATCH', f'/api/items/{iid}/status', {'status': 'removed'})
    call(buyer, 'GET', f'/api/items/{iid}', expected=404)
    call(seller, 'PATCH', f'/api/items/{iid}/status', {'status': 'available'})
    mid = call(buyer, 'POST', f'/api/items/{iid}/messages', {'content': '你好，还在吗？'}, 201)['data']['message_id']
    call(seller, 'POST', f'/api/items/{iid}/messages', {
        'content': '还在，可以面交。', 'receiver_id': accounts[1][1]['user_id']
    }, 201)
    assert len(call(buyer, 'GET', f'/api/items/{iid}/messages')['data']) == 2
    assert call(outsider, 'GET', f'/api/items/{iid}/messages')['data'] == []
    call(buyer, 'PATCH', f'/api/messages/{mid}/read', {}, 403)
    call(seller, 'PATCH', f'/api/messages/{mid}/read', {})
    call(buyer, 'POST', f'/api/items/{iid}/reservation', {'buyer_id': accounts[1][1]['user_id']}, 403)
    trade = call(seller, 'POST', f'/api/items/{iid}/reservation', {'buyer_id': accounts[1][1]['user_id']})['data']
    tid = trade['transaction_id']
    assert trade['item_status'] == trade['transaction_status'] == 'reserved'
    call(seller, 'POST', f'/api/items/{iid}/reservation', {'buyer_id': accounts[1][1]['user_id']}, 409)
    call(seller, 'PATCH', f'/api/items/{iid}/status', {'status': 'removed'}, 409)
    call(buyer, 'PATCH', f'/api/transactions/{tid}/status', {'status': 'completed'}, 403)
    cancelled = call(seller, 'PATCH', f'/api/transactions/{tid}/status', {'status': 'cancelled'})['data']
    assert cancelled['item_status'] == 'available' and cancelled['transaction_status'] == 'cancelled'
    again = call(seller, 'POST', f'/api/items/{iid}/reservation', {'buyer_id': accounts[1][1]['user_id']})['data']
    assert again['transaction_id'] == tid
    completed = call(seller, 'PATCH', f'/api/transactions/{tid}/status', {'status': 'completed'})['data']
    assert completed['item_status'] == 'sold' and completed['transaction_status'] == 'completed'
    assert call(buyer, 'GET', f'/api/items/{iid}')['data']['status'] == 'sold'
    call(seller, 'PATCH', f'/api/items/{iid}/status', {'status': 'available'}, 409)
    call(seller, 'PATCH', f'/api/transactions/{tid}/status', {'status': 'cancelled'}, 409)
    trades = call(buyer, 'GET', '/api/me/transactions')['data']
    trade = next(t for t in trades if t['transaction_id'] == tid)
    assert trade['completed_at'] is not None and trade['transaction_status'] == 'completed'
    assert call(outsider, 'GET', '/api/me/transactions')['data'] == []
    call(seller, 'POST', '/api/auth/logout', {})
    call(seller, 'GET', '/api/me/items', expected=401)
    call(seller, 'POST', '/api/items', {}, 401)
    print(f'\nALL {passed} HTTP checks passed. Test item_id={iid}, transaction_id={tid}')
    print('Test records were retained; no existing records were reset or deleted.')
    return passed


if __name__ == '__main__':
    try:
        run(sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:5001')
    except Exception as error:
        print(f'CHECK FAILED: {error}', file=sys.stderr)
        sys.exit(1)
