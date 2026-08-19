"""Auth routes: Google OAuth login, logout, session status."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_session_token, get_current_user, verify_google_id_token
from app.db.models import User
from app.db.session import get_db
from app.schemas.schemas import AuthStatus, GoogleLoginRequest, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/google")
async def google_login(body: GoogleLoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    """Verify the Google ID token, upsert the user, issue a session cookie."""
    payload = verify_google_id_token(body.credential)

    google_sub = payload.get("sub")
    if not google_sub:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Google token missing 'sub'.")

    email = payload.get("email", "")
    name = payload.get("name")
    picture = payload.get("picture")

    # Upsert by google_sub.
    res = await db.execute(select(User).where(User.google_sub == google_sub))
    user = res.scalar_one_or_none()
    if user is None:
        user = User(google_sub=google_sub, email=email, name=name, avatar_url=picture)
        db.add(user)
        await db.flush()
    else:
        # Refresh name/picture if changed.
        user.name = name or user.name
        user.avatar_url = picture or user.avatar_url
        user.email = email or user.email

    await db.commit()

    token = create_session_token(user.id)
    response.set_cookie(
        key="session",
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )
    return {"ok": True, "user": UserOut.model_validate(user)}


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(key="session", path="/")
    return {"ok": True}


@router.get("/me", response_model=AuthStatus)
async def me(user: User = Depends(get_current_user)):
    return AuthStatus(authenticated=True, user=UserOut.model_validate(user))
