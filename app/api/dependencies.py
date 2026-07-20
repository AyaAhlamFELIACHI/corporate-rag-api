"""
Dépendances FastAPI réutilisables pour protéger les endpoints par JWT.
"""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.security import decode_access_token
from app.services.user_store import User, get_user

# tokenUrl pointe vers l'endpoint qui délivre le token (utilisé par la doc Swagger /docs)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_current_user(token: str = Depends(oauth2_scheme)) -> User:
    """
    Décode le JWT fourni dans le header Authorization, et retourne l'utilisateur associé.
    Lève une 401 si le token est absent, invalide, expiré, ou si l'utilisateur n'existe plus.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Impossible de valider les identifiants.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    username: str | None = payload.get("sub")
    if username is None:
        raise credentials_exception

    user = get_user(username)
    if user is None:
        raise credentials_exception

    return user
