import json, hmac, hashlib, uuid, os
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from flask_jwt_extended import create_access_token
from .extensions import db
from .models import User, Plan, Subscription, Payment, WatchHistory, utcnow
from .security import require_user
from .billing import activate_subscription, expire_subscriptions, send_receipt_email

api = Blueprint("api", __name__)

def plan_dict(p):
    return {"id": p.id, "code": p.code, "name": p.name, "price": p.price_paise/100,
            "price_paise": p.price_paise, "duration_months": p.duration_months,
            "features": json.loads(p.features_json)}

def current_active(user_id):
    expire_subscriptions()
    return Subscription.query.filter_by(user_id=user_id, status="active").order_by(Subscription.expires_at.desc()).first()

@api.get("/plans")
def plans():
    return jsonify(plans=[plan_dict(p) for p in Plan.query.order_by(Plan.sort_order).all()])

@api.post("/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name, email, password = (data.get("name","").strip(), data.get("email","").strip().lower(), data.get("password",""))
    if not name or len(name) > 100 or "@" not in email or len(password) < 8:
        return jsonify(error="Enter a name, valid email, and password of at least 8 characters"), 400
    if User.query.filter_by(email=email).first():
        return jsonify(error="An account with this email already exists"), 409
    user = User(name=name, email=email, password_hash=generate_password_hash(password))
    db.session.add(user); db.session.flush()
    free = Plan.query.filter_by(code="free").first()
    from datetime import timedelta
    db.session.add(Subscription(user_id=user.id, plan_id=free.id, status="active",
        started_at=utcnow(), expires_at=datetime(2099,12,31)))
    db.session.commit()
    token = create_access_token(identity=str(user.id))
    return jsonify(token=token, user={"id":user.id,"name":user.name,"email":user.email}), 201

@api.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    user = User.query.filter_by(email=data.get("email","").strip().lower()).first()
    if not user or not check_password_hash(user.password_hash, data.get("password","")):
        return jsonify(error="Invalid email or password"), 401
    return jsonify(token=create_access_token(identity=str(user.id)),
        user={"id":user.id,"name":user.name,"email":user.email})

@api.get("/me")
@require_user
def me(user):
    sub = current_active(user.id)
    if not sub:
        free = Plan.query.filter_by(code="free").first()
        sub = Subscription(user_id=user.id, plan_id=free.id, status="active",
            started_at=utcnow(), expires_at=datetime(2099,12,31))
        db.session.add(sub); db.session.commit()
    return jsonify(user={"id":user.id,"name":user.name,"email":user.email},
        subscription={"plan":plan_dict(sub.plan),"status":sub.status,
        "started_at":sub.started_at.isoformat(),"expires_at":sub.expires_at.isoformat(),
        "days_remaining":max(0,(sub.expires_at.date()-utcnow().date()).days),
        "auto_renew":sub.auto_renew})

@api.post("/billing/order")
@require_user
def create_order(user):
    data = request.get_json(silent=True) or {}
    plan = Plan.query.filter_by(code=data.get("plan_code")).first()
    if not plan or plan.code == "free":
        return jsonify(error="Choose a valid paid plan"), 400
    active = current_active(user.id)
    if active and active.plan.code == plan.code:
        return jsonify(error="You already have this plan active"), 409
    invoice = "SV-" + datetime.utcnow().strftime("%Y%m%d") + "-" + uuid.uuid4().hex[:8].upper()
    payment = Payment(user_id=user.id, plan_id=plan.id, invoice_number=invoice,
                      amount_paise=plan.price_paise, status="created")
    key_id, key_secret = current_app.config["RAZORPAY_KEY_ID"], current_app.config["RAZORPAY_KEY_SECRET"]
    if key_id and key_secret:
        import razorpay
        client = razorpay.Client(auth=(key_id, key_secret))
        order = client.order.create({"amount":plan.price_paise,"currency":"INR",
            "receipt":invoice,"notes":{"user_id":str(user.id),"plan":plan.code}})
        payment.razorpay_order_id = order["id"]
    else:
        # Local development demo mode; never use this as a production payment path.
        payment.razorpay_order_id = "demo_order_" + uuid.uuid4().hex
    db.session.add(payment); db.session.commit()
    return jsonify(order_id=payment.razorpay_order_id, amount=payment.amount_paise,
        currency="INR", invoice_number=invoice, key_id=key_id or None,
        demo_mode=not bool(key_id and key_secret))

@api.post("/billing/verify")
@require_user
def verify_payment(user):
    data = request.get_json(silent=True) or {}
    order_id, payment_id, signature = data.get("razorpay_order_id"), data.get("razorpay_payment_id"), data.get("razorpay_signature")
    payment = Payment.query.filter_by(razorpay_order_id=order_id, user_id=user.id).first()
    if not payment:
        return jsonify(error="Payment order not found"), 404
    if payment.status == "paid":
        return jsonify(message="Payment already processed", status="paid"), 200
    if payment.status != "created":
        return jsonify(error="This payment cannot be verified"), 409

    demo = order_id.startswith("demo_order_")
    if demo:
        if data.get("demo_confirm") is not True:
            return jsonify(error="Demo payment confirmation missing"), 400
        payment.razorpay_payment_id = "demo_pay_" + uuid.uuid4().hex
    else:
        secret = current_app.config["RAZORPAY_KEY_SECRET"]
        expected = hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
        if not secret or not payment_id or not signature or not hmac.compare_digest(expected, signature):
            payment.status = "failed"; db.session.commit()
            return jsonify(error="Payment signature verification failed"), 400
        payment.razorpay_payment_id = payment_id
    try:
        sub = activate_subscription(payment)
        try:
            send_receipt_email(user, payment, sub, current_app.config["SUPPORT_EMAIL"])
        except Exception:
            current_app.logger.exception("Receipt email could not be sent")
        return jsonify(message="Subscription activated", status="paid",
            invoice_number=payment.invoice_number, expires_at=sub.expires_at.isoformat())
    except ValueError as exc:
        db.session.rollback()
        return jsonify(error=str(exc)), 409

@api.post("/billing/cancel-order")
@require_user
def cancel_order(user):
    data = request.get_json(silent=True) or {}
    payment = Payment.query.filter_by(razorpay_order_id=data.get("order_id"), user_id=user.id).first()
    if not payment:
        return jsonify(error="Order not found"), 404
    if payment.status == "created":
        payment.status = "cancelled"; db.session.commit()
    return jsonify(status=payment.status)

@api.get("/billing/history")
@require_user
def billing_history(user):
    rows = Payment.query.filter_by(user_id=user.id).order_by(Payment.created_at.desc()).all()
    return jsonify(payments=[{"invoice_number":p.invoice_number,"plan":p.plan.name,
        "amount":p.amount_paise/100,"currency":p.currency,"status":p.status,
        "payment_id":p.razorpay_payment_id,"order_id":p.razorpay_order_id,
        "created_at":p.created_at.isoformat()} for p in rows])

@api.post("/subscription/cancel")
@require_user
def cancel_subscription(user):
    sub = current_active(user.id)
    if not sub or sub.plan.code == "free":
        return jsonify(error="No paid subscription to cancel"), 400
    sub.auto_renew = False
    # Cancellation stops renewal; access remains until expiry.
    db.session.commit()
    return jsonify(message="Auto-renewal disabled. Access remains until the expiry date.")

@api.get("/content/premium")
@require_user
def premium_content(user):
    sub = current_active(user.id)
    if not sub or sub.plan.code == "free":
        return jsonify(error="An active paid subscription is required"), 403
    return jsonify(content=[{"id":1,"title":"Advanced Python Masterclass"},
        {"id":2,"title":"Full-Stack System Design"}], access="granted")

@api.post("/watch-history")
@require_user
def add_watch_history(user):
    data = request.get_json(silent=True) or {}
    title = data.get("video_title","").strip()
    if not title or len(title)>200:
        return jsonify(error="Video title is required (max 200 characters)"), 400
    item = WatchHistory(user_id=user.id, video_title=title)
    db.session.add(item); db.session.commit()
    return jsonify(id=item.id, video_title=item.video_title), 201

@api.get("/watch-history")
@require_user
def watch_history(user):
    rows = WatchHistory.query.filter_by(user_id=user.id).order_by(WatchHistory.watched_at.desc()).all()
    return jsonify(items=[{"id":x.id,"video_title":x.video_title,"watched_at":x.watched_at.isoformat()} for x in rows])

@api.post("/webhooks/razorpay")
def razorpay_webhook():
    secret = current_app.config["RAZORPAY_WEBHOOK_SECRET"]
    signature = request.headers.get("X-Razorpay-Signature","")
    raw = request.get_data()
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest() if secret else ""
    if not secret or not hmac.compare_digest(expected, signature):
        return jsonify(error="Invalid webhook signature"), 400
    event = request.get_json(silent=True) or {}
    # Webhook is audit/notification input. Activation is done only by authenticated
    # checkout verification in this demo; production should reconcile captured events.
    current_app.logger.info("Received Razorpay webhook event: %s", event.get("event"))
    return jsonify(received=True)
