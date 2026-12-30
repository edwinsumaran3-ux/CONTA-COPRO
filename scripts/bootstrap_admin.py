"""Create the first active administrator for an empty CONTA-COPRO database.

Run from the project root with Railway's environment available, for example:
    railway run python scripts/bootstrap_admin.py
"""

import asyncio
import getpass
from uuid import UUID

from sqlalchemy import func, select

from src.domain.models.accounting import Tenant, User
from src.infrastructure.db.session import AsyncSessionLocal
from src.infrastructure.security.auth import hash_password

DEFAULT_TENANT_ID = UUID("11111111-1111-1111-1111-111111111111")


async def main() -> None:
    legal_name = input("Razón social del primer tenant: ").strip()
    nit = input("NIT del primer tenant: ").strip()
    email = input("Correo del administrador: ").strip().lower()
    password = getpass.getpass("Contraseña inicial (mínimo 12 caracteres): ")
    confirmation = getpass.getpass("Confirmar contraseña: ")

    if not legal_name or not nit or not email:
        raise SystemExit("La razón social, el NIT y el correo son obligatorios.")
    if len(password) < 12:
        raise SystemExit("La contraseña debe tener al menos 12 caracteres.")
    if password != confirmation:
        raise SystemExit("Las contraseñas no coinciden.")

    async with AsyncSessionLocal() as session:
        tenant = await session.get(Tenant, DEFAULT_TENANT_ID)
        if tenant is None:
            existing_nit = await session.scalar(select(Tenant).where(Tenant.nit == nit))
            if existing_nit is not None:
                raise SystemExit("Ese NIT ya está asociado a otro tenant.")
            tenant = Tenant(id=DEFAULT_TENANT_ID, legal_name=legal_name, nit=nit, status="ACTIVE")
            session.add(tenant)
            await session.flush()

        existing_user = await session.scalar(
            select(User).where(
                User.tenant_id == DEFAULT_TENANT_ID,
                func.lower(User.email) == email,
            )
        )
        if existing_user is not None:
            raise SystemExit("Ya existe un usuario con ese correo en el tenant inicial.")

        session.add(
            User(
                tenant_id=DEFAULT_TENANT_ID,
                email=email,
                password_hash=hash_password(password),
                role="ADMIN",
                is_active=True,
            )
        )
        await session.commit()

    print(f"Administrador creado para {legal_name} ({email}). Guarda la contraseña fuera del repositorio.")


if __name__ == "__main__":
    asyncio.run(main())
