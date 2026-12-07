import json
from .extensions import db
from .models import Plan

PLANS = [
    ("free", "Free", 0, 1, ["Selected free videos", "480p streaming", "30 minutes daily watch time", "1 download per day", "Ads supported"]),
    ("bronze", "Bronze", 9900, 1, ["All standard videos", "720p streaming", "2 hours daily watch time", "5 downloads per day", "Limited ads"]),
    ("silver", "Silver", 24900, 3, ["All videos", "1080p streaming", "Unlimited watch time", "20 downloads per day", "Ad-free viewing", "Priority content"]),
    ("gold", "Gold", 79900, 12, ["All videos and premium courses", "4K where available", "Unlimited watch time and downloads", "Ad-free viewing", "Priority support", "Exclusive early access"]),
]
def seed_plans():
    for i, (code, name, price, months, features) in enumerate(PLANS):
        plan = Plan.query.filter_by(code=code).first()
        if not plan:
            db.session.add(Plan(code=code, name=name, price_paise=price,
                duration_months=months, features_json=json.dumps(features), sort_order=i))
    db.session.commit()
