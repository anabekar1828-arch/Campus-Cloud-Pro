"""Integration smoke test against the live Coolify instance.

Run with: python -m scripts.smoke_test_coolify

This bypasses auth and exercises the CoolifyClient + provisioning modules
directly, to verify the wiring works against the real API before the frontend
is built. Safe to re-run; it cleans up the resources it creates.
"""
from __future__ import annotations

import asyncio
import sys

from app.coolify.applications import create_app_service
from app.coolify.client import CoolifyClient
from app.coolify.databases import create_postgres
from app.coolify.helpers import generate_subdomain
from app.coolify.storage import create_minio
from app.core.config import settings
import uuid


async def main() -> None:
    coolify = CoolifyClient()
    try:
        print(f"Coolify version: {await coolify.version()}")

        # Use the existing "first-project" for the smoke test.
        project_uuid = "k8k0610b0li52mqvah5xzsnk"
        env_name = "production"

        # --- App Service (public nginx image) ---
        domain = generate_subdomain("smoke", uuid.uuid4())
        print(f"\n[1/3] Creating app service (nginx) at {domain} ...")
        app = await create_app_service(
            coolify,
            project_uuid,
            env_name,
            name="smoke-app",
            image_name="nginx",
            image_tag="alpine",
            ports_exposes="80",
            domains=domain,
            instant_deploy=True,
        )
        app_uuid = app.get("uuid")
        print(f"  created app uuid={app_uuid}")
        await asyncio.sleep(5)
        app_info = await coolify.get_application(app_uuid)
        print(f"  status={app_info.get('status')} fqdn={app_info.get('fqdn')}")

        # --- Postgres DB (public) ---
        print("\n[2/3] Creating public Postgres DB ...")
        db_obj, pg_user, pg_password, pg_db = await create_postgres(
            coolify, project_uuid, env_name, name="smoke-pg", instant_deploy=True
        )
        db_uuid = db_obj.get("uuid")
        print(f"  created db uuid={db_uuid} public_port={db_obj.get('public_port')}")
        print(f"  user={pg_user} db={pg_db} (password hidden)")
        await asyncio.sleep(5)
        db_info = await coolify.get_database(db_uuid)
        print(f"  status={db_info.get('status')} is_public={db_info.get('is_public')} public_port={db_info.get('public_port')}")

        # --- Blob storage (MinIO) ---
        sdomain = generate_subdomain("smoke", uuid.uuid4())
        print(f"\n[3/3] Creating MinIO blob storage at {sdomain} ...")
        service, access_key, secret_key = await create_minio(
            coolify, project_uuid, env_name, name="smoke-minio", domain=sdomain, instant_deploy=True
        )
        svc_uuid = service.get("uuid")
        print(f"  created service uuid={svc_uuid}")
        print(f"  access_key={access_key} (secret hidden)")
        await asyncio.sleep(8)
        svc_info = await coolify.get_service(svc_uuid)
        print(f"  applications={[(a.get('name'), a.get('status'), a.get('fqdn')) for a in svc_info.get('applications', [])]}")

        # --- Cleanup ---
        print("\nCleaning up smoke-test resources ...")
        for kind, cuuid in [("application", app_uuid), ("database", db_uuid), ("service", svc_uuid)]:
            try:
                if kind == "application":
                    await coolify.delete_application(cuuid)
                elif kind == "database":
                    await coolify.delete_database(cuuid)
                elif kind == "service":
                    await coolify.delete_service(cuuid)
                print(f"  deleted {kind} {cuuid}")
            except Exception as e:
                print(f"  FAILED to delete {kind} {cuuid}: {e}")

        print("\nSmoke test PASSED ✓")
    finally:
        await coolify.aclose()


if __name__ == "__main__":
    asyncio.run(main())
