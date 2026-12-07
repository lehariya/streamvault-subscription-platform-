import os, smtplib
from email.message import EmailMessage
from datetime import datetime, timedelta
from .extensions import db
from .models import Subscription, Payment, utcnow

def add_months(dt, months):
    # Calendar-month arithmetic without an extra dependency.
    import calendar
    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)

def activate_subscription(payment):
    """Idempotent: only a verified, not-yet-paid payment can activate."""
    if payment.status == "paid" and payment.subscription_id:
        return payment.subscription
    if payment.status != "created":
        raise ValueError("Payment is not eligible for activation")
    now = utcnow()
    existing = Subscription.query.filter_by(user_id=payment.user_id, status="active").first()
    # An upgrade starts immediately; the previous subscription is ended.
    if existing:
        existing.status = "replaced"
    sub = Subscription(
        user_id=payment.user_id, plan_id=payment.plan_id, status="active",
        started_at=now, expires_at=add_months(now, payment.plan.duration_months),
        auto_renew=False
    )
    db.session.add(sub)
    payment.subscription = sub
    payment.status = "paid"
    payment.paid_at = now
    db.session.commit()
    return sub

def expire_subscriptions():
    now = utcnow()
    expired = Subscription.query.filter(
        Subscription.status == "active", Subscription.expires_at <= now
    ).all()
    for sub in expired:
        sub.status = "expired"
    db.session.commit()
    return len(expired)

def send_receipt_email(user, payment, subscription, support_email):
    host, username, password = (os.getenv("SMTP_HOST"), os.getenv("SMTP_USERNAME"), os.getenv("SMTP_PASSWORD"))
    if not host or not username or not password:
        return False
    msg = EmailMessage()
    msg["Subject"] = f"Your StreamVault receipt – {payment.invoice_number}"
    msg["From"] = os.getenv("MAIL_FROM", username)
    msg["To"] = user.email
    msg.set_content(
        f"""Hello {user.name},

Your StreamVault subscription payment was verified successfully.

Plan: {payment.plan.name}
Invoice: {payment.invoice_number}
Amount: INR {payment.amount_paise / 100:.2f}
Payment ID: {payment.razorpay_payment_id or 'Demo payment'}
Order ID: {payment.razorpay_order_id or 'Local demo'}
Status: {payment.status}
Valid from: {subscription.started_at}
Valid until: {subscription.expires_at}

For help, contact {support_email}.

Thank you,
StreamVault"""
    )
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587"))) as server:
        server.starttls()
        server.login(username, password)
        server.send_message(msg)
    return True
