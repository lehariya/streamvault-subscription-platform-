from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from .models import User

def current_user():
    identity = get_jwt_identity()
    return db_user(identity)

def db_user(identity):
    from .extensions import db
    try:
        return db.session.get(User, int(identity))
    except (TypeError, ValueError):
        return None

def require_user(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = current_user()
        if not user:
            return jsonify(error="User account not found"), 401
        return fn(user, *args, **kwargs)
    return wrapper
