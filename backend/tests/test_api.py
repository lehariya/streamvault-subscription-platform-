def register(client):
    r=client.post("/api/auth/register",json={"name":"Test User","email":"test@example.com","password":"password123"})
    assert r.status_code==201
    return r.get_json()["token"]

def test_health_and_plans(client):
    assert client.get("/api/health").get_json()["status"]=="ok"
    plans=client.get("/api/plans").get_json()["plans"]
    assert [p["code"] for p in plans]==["free","bronze","silver","gold"]

def test_payment_demo_activates_subscription(client):
    token=register(client); headers={"Authorization":f"Bearer {token}"}
    order=client.post("/api/billing/order",json={"plan_code":"bronze"},headers=headers)
    assert order.status_code==200
    data=order.get_json()
    verify=client.post("/api/billing/verify",json={"razorpay_order_id":data["order_id"],"demo_confirm":True},headers=headers)
    assert verify.status_code==200
    assert client.get("/api/content/premium",headers=headers).status_code==200
    assert client.get("/api/billing/history",headers=headers).get_json()["payments"][0]["status"]=="paid"

def test_free_user_cannot_access_premium(client):
    token=register(client); headers={"Authorization":f"Bearer {token}"}
    assert client.get("/api/content/premium",headers=headers).status_code==403

def test_duplicate_verification_is_idempotent(client):
    token=register(client); headers={"Authorization":f"Bearer {token}"}
    order=client.post("/api/billing/order",json={"plan_code":"bronze"},headers=headers).get_json()
    payload={"razorpay_order_id":order["order_id"],"demo_confirm":True}
    assert client.post("/api/billing/verify",json=payload,headers=headers).status_code==200
    assert client.post("/api/billing/verify",json=payload,headers=headers).status_code==200
