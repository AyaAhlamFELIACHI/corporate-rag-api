"""
Store utilisateur simplifié, en mémoire, pour la démonstration du contrôle d'accès.

⚠️ En production, remplacer par une vraie table (Postgres) avec des utilisateurs créés
via un processus d'inscription/admin — jamais de mots de passe en dur dans le code.
"""
from dataclasses import dataclass

from app.core.security import hash_password, verify_password


@dataclass
class User:
    username: str
    hashed_password: str
    department: str | None = None


# Utilisateurs de démonstration : deux départements différents pour illustrer
# le filtrage des documents par contrôle d'accès.
_USERS: dict[str, User] = {
    "alice": User(username="alice", hashed_password=hash_password("alice123"), department="rh"),
    "bob": User(username="bob", hashed_password=hash_password("bob123"), department="finance"),
    "admin": User(username="admin", hashed_password=hash_password("admin123"), department=None),  # accès total
}


def get_user(username: str) -> User | None:
    return _USERS.get(username)


def authenticate_user(username: str, password: str) -> User | None:
    user = get_user(username)
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user
