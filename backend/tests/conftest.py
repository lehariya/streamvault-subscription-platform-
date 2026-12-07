import pytest
from app import create_app
from app.extensions import db

@pytest.fixture()
def app():
    app = create_app({"TESTING":True, "SQLALCHEMY_DATABASE_URI":"sqlite://",
        "JWT_SECRET_KEY":"test-secret", "FRONTEND_ORIGIN":"http://localhost:5173"})
    with app.app_context():
        db.drop_all(); db.create_all()
        from app.seed import seed_plans
        seed_plans()
        yield app
        db.session.remove(); db.drop_all()

@pytest.fixture()
def client(app):
    return app.test_client()
