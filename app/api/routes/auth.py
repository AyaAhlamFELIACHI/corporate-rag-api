"""
Endpoint d'authentification : échange identifiants contre un JWT.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.dependencies import get_current_user
from app.core.security import create_access_token
from app.models.schemas import Token, UserPublic
from app.services.user_store import User, authenticate_user

router = APIRouter()


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Authentifie l'utilisateur (username/password) et retourne un JWT.
    Utilise OAuth2PasswordRequestForm pour être compatible avec la doc Swagger (/docs)
    et le bouton "Authorize" natif de FastAPI.
    """
    user = authenticate_user(form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Nom d'utilisateur ou mot de passe incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.username, "department": user.department})
    return Token(access_token=access_token)


@router.get("/me", response_model=UserPublic)
async def read_current_user(current_user: User = Depends(get_current_user)):
    """Retourne les informations de l'utilisateur actuellement authentifié."""
    return UserPublic(username=current_user.username, department=current_user.department)
