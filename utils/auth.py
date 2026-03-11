"""
Gestion de l'authentification : session Flask, helpers login/logout.
"""

import flask
from werkzeug.security import check_password_hash, generate_password_hash
from models import get_session, User
from datetime import datetime


SESSION_KEY = "sga_user_id"
SESSION_ROLE = "sga_user_role"
SESSION_NAME = "sga_user_name"


def login_user(username: str, password: str) -> dict | None:
    """
    Vérifie les credentials et crée la session.
    Retourne le dict utilisateur ou None si échec.
    """
    db = get_session()
    try:
        user = db.query(User).filter_by(username=username, is_active=True).first()
        if user and check_password_hash(user.password_hash, password):
            user.last_login = datetime.utcnow()
            db.commit()
            flask.session[SESSION_KEY] = user.id
            flask.session[SESSION_ROLE] = user.role
            flask.session[SESSION_NAME] = user.full_name
            flask.session.permanent = True
            return {"id": user.id, "role": user.role, "name": user.full_name}
    finally:
        db.close()
    return None


def logout_user():
    flask.session.pop(SESSION_KEY, None)
    flask.session.pop(SESSION_ROLE, None)
    flask.session.pop(SESSION_NAME, None)


def get_current_user() -> dict | None:
    uid = flask.session.get(SESSION_KEY)
    if not uid:
        return None
    return {
        "id": uid,
        "role": flask.session.get(SESSION_ROLE, "teacher"),
        "name": flask.session.get(SESSION_NAME, "Utilisateur"),
    }


def is_authenticated() -> bool:
    return SESSION_KEY in flask.session


def require_admin() -> bool:
    return flask.session.get(SESSION_ROLE) == "admin"


def change_password(user_id: int, old_password: str, new_password: str) -> bool:
    db = get_session()
    try:
        user = db.query(User).filter_by(id=user_id).first()
        if user and check_password_hash(user.password_hash, old_password):
            user.password_hash = generate_password_hash(new_password)
            db.commit()
            return True
    finally:
        db.close()
    return False


def create_user(username, password, full_name, role="teacher", email=None) -> bool:
    db = get_session()
    try:
        if db.query(User).filter_by(username=username).first():
            return False
        user = User(
            username=username,
            password_hash=generate_password_hash(password),
            full_name=full_name,
            role=role,
            email=email,
        )
        db.add(user)
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False
    finally:
        db.close()
