from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.domain.models.accounting import RefreshToken, User
from src.infrastructure.db.session import get_session
from src.infrastructure.security.auth import TokenService, verify_password

router = APIRouter(prefix="/auth", tags=["Security"])


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    tenant_id: UUID | None = None


class GoogleAuthRequest(BaseModel):
    credential: str
    tenant_id: UUID | None = None


class GoogleTokenRequest(BaseModel):
    access_token: str
    tenant_id: UUID | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


def _plan_for_user(user: User) -> str:
    # La tabla de planes solo tiene asignación explícita para el superadmin.
    # Los usuarios regulares permanecen en BASIC hasta que exista una fuente
    # persistente de suscripción por tenant.
    return "CONTA_PRO" if user.role.upper() in {"SUPER_ADMIN", "CONTA_PRO"} else "BASIC"


def _access_token(user: User) -> str:
    return TokenService().create_access_token(
        tenant_id=str(user.tenant_id),
        user_id=str(user.id),
        role=user.role,
        plan=_plan_for_user(user),
    )


async def _find_active_user(
    session: AsyncSession,
    email: str,
    tenant_id: UUID | None = None,
) -> User:
    query = select(User).where(
        func.lower(User.email) == email.strip().lower(),
        User.is_active.is_(True),
    )
    if tenant_id is not None:
        query = query.where(User.tenant_id == tenant_id)

    users = list((await session.execute(query.limit(2))).scalars().all())
    if len(users) != 1:
        raise HTTPException(status_code=401, detail="Credenciales inválidas o cuenta no disponible.")
    return users[0]


async def _issue_tokens(session: AsyncSession, user: User) -> dict[str, object]:
    now = datetime.now(timezone.utc)
    refresh_token = TokenService.new_refresh_token()
    session.add(
        RefreshToken(
            tenant_id=user.tenant_id,
            user_id=user.id,
            token_hash=TokenService.hash_refresh_token(refresh_token),
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    await session.commit()
    return {
        "token_type": "bearer",
        "access_token": _access_token(user),
        "refresh_token": refresh_token,
        "expires_in_minutes": settings.access_token_minutes,
        "user": {
            "id": str(user.id),
            "tenant_id": str(user.tenant_id),
            "email": user.email,
            "role": user.role,
            "plan": _plan_for_user(user),
        },
    }


async def _google_user(
    session: AsyncSession,
    email: str,
    tenant_id: UUID | None,
) -> User:
    if not email:
        raise HTTPException(status_code=401, detail="Google no devolvió un correo verificado.")
    return await _find_active_user(session, email, tenant_id)


@router.get("/well-known")
async def well_known():
    return {
        "issuer": settings.app_name,
        "token_endpoint": "/api/v1/auth/login",
        "refresh_endpoint": "/api/v1/auth/refresh",
        "grant_types_supported": ["password", "refresh_token", "google"],
        "rbac_roles": ["ADMIN", "CONTROLLER", "ACCOUNTANT", "AUDITOR", "TREASURY", "TAX"],
        "abac_context": ["tenant_id", "company_id", "cost_center", "role", "scope"],
    }


@router.post("/login")
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_session)):
    user = await _find_active_user(session, payload.email, payload.tenant_id)
    if not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales inválidas o cuenta no disponible.")
    return await _issue_tokens(session, user)


@router.post("/google-token")
async def google_sign_in_token(
    payload: GoogleTokenRequest,
    session: AsyncSession = Depends(get_session),
):
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {payload.access_token}"},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="No se pudo verificar la cuenta de Google.") from exc

    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Token de Google inválido o expirado.")
    info = response.json()
    if info.get("email_verified") is not True:
        raise HTTPException(status_code=401, detail="Google no confirmó el correo de la cuenta.")
    user = await _google_user(session, str(info.get("email", "")), payload.tenant_id)
    return await _issue_tokens(session, user)


@router.post("/google")
async def google_sign_in(
    payload: GoogleAuthRequest,
    session: AsyncSession = Depends(get_session),
):
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google Sign-In no está configurado.")

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": payload.credential},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="No se pudo verificar la cuenta de Google.") from exc

    if response.status_code != 200:
        raise HTTPException(status_code=401, detail="Token de Google inválido o expirado.")
    info = response.json()
    if info.get("aud") != settings.google_client_id or info.get("email_verified") not in (True, "true"):
        raise HTTPException(status_code=401, detail="Token de Google no válido para esta aplicación.")
    user = await _google_user(session, str(info.get("email", "")), payload.tenant_id)
    return await _issue_tokens(session, user)


@router.post("/dev-token", include_in_schema=False)
async def dev_token_disabled():
    raise HTTPException(status_code=404, detail="Not found")


@router.post("/refresh")
async def refresh(payload: RefreshRequest, session: AsyncSession = Depends(get_session)):
    now = datetime.now(timezone.utc)
    previous_hash = TokenService.hash_refresh_token(payload.refresh_token)
    result = await session.execute(
        select(RefreshToken)
        .where(
            RefreshToken.token_hash == previous_hash,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .with_for_update()
    )
    current = result.scalar_one_or_none()
    if current is None:
        raise HTTPException(status_code=401, detail="Refresh token inválido, vencido o revocado.")

    user_result = await session.execute(
        select(User).where(
            User.id == current.user_id,
            User.tenant_id == current.tenant_id,
            User.is_active.is_(True),
        )
    )
    user = user_result.scalar_one_or_none()
    if user is None:
        current.revoked_at = now
        await session.commit()
        raise HTTPException(status_code=401, detail="La cuenta no está disponible.")

    new_refresh = TokenService.new_refresh_token()
    new_hash = TokenService.hash_refresh_token(new_refresh)
    current.revoked_at = now
    current.replaced_by_token_hash = new_hash
    session.add(
        RefreshToken(
            tenant_id=user.tenant_id,
            user_id=user.id,
            token_hash=new_hash,
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    await session.commit()
    return {
        "token_type": "bearer",
        "access_token": _access_token(user),
        "refresh_token": new_refresh,
        "expires_in_minutes": settings.access_token_minutes,
    }
