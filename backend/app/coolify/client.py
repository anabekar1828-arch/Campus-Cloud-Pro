"""Thin async httpx wrapper around the Coolify REST API.

One method per endpoint we use. Field names verified against the live
OpenAPI spec of Coolify 4.1.2 (see /memories/repo/coolify-vm-setup.md).
"""
from __future__ import annotations

import base64
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings


class CoolifyError(Exception):
    def __init__(self, status: int, message: str, payload: Optional[Dict[str, Any]] = None):
        super().__init__(f"Coolify API error {status}: {message}")
        self.status = status
        self.message = message
        self.payload = payload


class CoolifyClient:
    def __init__(self, base_url: Optional[str] = None, token: Optional[str] = None):
        self.base_url = (base_url or settings.coolify_api_base).rstrip("/")
        self.token = token or settings.coolify_api_token
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=httpx.Timeout(60.0, connect=10.0),
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "CoolifyClient":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.aclose()

    # --- low-level ---
    async def _request(self, method: str, path: str, **kwargs) -> Any:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        resp = await self._client.request(method, url, **kwargs)
        if resp.status_code >= 400:
            try:
                payload = resp.json()
                msg = payload.get("message") or payload.get("error") or resp.text
            except Exception:
                payload = None
                msg = resp.text
            raise CoolifyError(resp.status_code, msg, payload)
        if resp.status_code == 204 or not resp.content:
            return None
        # Some endpoints (e.g. /version) return a plain string, not JSON.
        content_type = resp.headers.get("content-type", "")
        if "application/json" not in content_type:
            return resp.text
        try:
            return resp.json()
        except Exception:
            return resp.text

    # --- version / health ---
    async def version(self) -> str:
        return await self._request("GET", "/version")

    async def health(self) -> Dict[str, Any]:
        return await self._request("GET", "/health")

    # --- projects ---
    async def list_projects(self) -> List[Dict[str, Any]]:
        return await self._request("GET", "/projects")

    async def create_project(self, name: str, description: Optional[str] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"name": name}
        if description:
            body["description"] = description
        return await self._request("POST", "/projects", json=body)

    async def get_project(self, uuid: str) -> Dict[str, Any]:
        return await self._request("GET", f"/projects/{uuid}")

    async def delete_project(self, uuid: str) -> Any:
        return await self._request("DELETE", f"/projects/{uuid}")

    async def create_environment(self, project_uuid: str, name: str) -> Dict[str, Any]:
        return await self._request("POST", f"/projects/{project_uuid}/environments", json={"name": name})

    async def get_environment(self, project_uuid: str, env_name_or_uuid: str) -> Dict[str, Any]:
        return await self._request("GET", f"/projects/{project_uuid}/{env_name_or_uuid}")

    # --- applications ---
    async def create_dockerimage_app(self, **fields) -> Dict[str, Any]:
        """POST /applications/dockerimage — required: project_uuid, server_uuid,
        environment_name|environment_uuid, docker_registry_image_name."""
        return await self._request("POST", "/applications/dockerimage", json=fields)

    async def create_public_app(self, **fields) -> Dict[str, Any]:
        """POST /applications/public — for git-based static sites.
        Required: project_uuid, server_uuid, environment_name|environment_uuid,
        git_repository, git_branch, build_pack."""
        return await self._request("POST", "/applications/public", json=fields)

    async def get_application(self, uuid: str) -> Dict[str, Any]:
        return await self._request("GET", f"/applications/{uuid}")

    async def update_application(self, uuid: str, **fields) -> Dict[str, Any]:
        return await self._request("PATCH", f"/applications/{uuid}", json=fields)

    async def delete_application(self, uuid: str) -> Any:
        return await self._request("DELETE", f"/applications/{uuid}")

    async def start_application(self, uuid: str) -> Any:
        return await self._request("GET", f"/applications/{uuid}/start")

    async def stop_application(self, uuid: str) -> Any:
        return await self._request("GET", f"/applications/{uuid}/stop")

    async def restart_application(self, uuid: str) -> Any:
        return await self._request("GET", f"/applications/{uuid}/restart")

    # --- envs ---
    async def list_app_envs(self, uuid: str) -> List[Dict[str, Any]]:
        return await self._request("GET", f"/applications/{uuid}/envs")

    async def create_app_env(self, uuid: str, key: str, value: str, **extra) -> Dict[str, Any]:
        body = {"key": key, "value": value, **extra}
        return await self._request("POST", f"/applications/{uuid}/envs", json=body)

    async def bulk_update_app_envs(self, uuid: str, data: List[Dict[str, str]]) -> Any:
        return await self._request("PATCH", f"/applications/{uuid}/envs/bulk", json={"data": data})

    async def delete_app_env(self, uuid: str, env_uuid: str) -> Any:
        return await self._request("DELETE", f"/applications/{uuid}/envs/{env_uuid}")

    # --- databases ---
    async def create_postgres(self, **fields) -> Dict[str, Any]:
        """POST /databases/postgresql — required: server_uuid, project_uuid,
        environment_name|environment_uuid. Has is_public, public_port."""
        return await self._request("POST", "/databases/postgresql", json=fields)

    async def list_databases(self) -> List[Dict[str, Any]]:
        return await self._request("GET", "/databases")

    async def get_database(self, uuid: str) -> Dict[str, Any]:
        return await self._request("GET", f"/databases/{uuid}")

    async def update_database(self, uuid: str, **fields) -> Dict[str, Any]:
        return await self._request("PATCH", f"/databases/{uuid}", json=fields)

    async def delete_database(self, uuid: str) -> Any:
        return await self._request("DELETE", f"/databases/{uuid}")

    async def start_database(self, uuid: str) -> Any:
        return await self._request("GET", f"/databases/{uuid}/start")

    async def stop_database(self, uuid: str) -> Any:
        return await self._request("GET", f"/databases/{uuid}/stop")

    async def restart_database(self, uuid: str) -> Any:
        return await self._request("GET", f"/databases/{uuid}/restart")

    # --- services (used for MinIO blob storage via docker_compose_raw) ---
    async def create_service(self, **fields) -> Dict[str, Any]:
        """POST /services — required: project_uuid, environment_name|environment_uuid,
        server_uuid. Has docker_compose_raw (base64), urls (array), name, instant_deploy."""
        return await self._request("POST", "/services", json=fields)

    async def get_service(self, uuid: str) -> Dict[str, Any]:
        return await self._request("GET", f"/services/{uuid}")

    async def update_service(self, uuid: str, **fields) -> Dict[str, Any]:
        return await self._request("PATCH", f"/services/{uuid}", json=fields)

    async def delete_service(self, uuid: str) -> Any:
        return await self._request("DELETE", f"/services/{uuid}")

    async def start_service(self, uuid: str) -> Any:
        return await self._request("GET", f"/services/{uuid}/start")

    async def stop_service(self, uuid: str) -> Any:
        return await self._request("GET", f"/services/{uuid}/stop")

    async def restart_service(self, uuid: str) -> Any:
        return await self._request("GET", f"/services/{uuid}/restart")

    # --- deploy / deployments ---
    async def deploy(self, uuid: str, force: bool = False) -> Dict[str, Any]:
        """POST /deploy with json body {uuid, force}. Returns {deployments: [...]}."""
        return await self._request("POST", "/deploy", json={"uuid": uuid, "force": force})

    async def get_deployment(self, deployment_uuid: str) -> Dict[str, Any]:
        return await self._request("GET", f"/deployments/{deployment_uuid}")

    async def list_deployments(self) -> List[Dict[str, Any]]:
        return await self._request("GET", "/deployments")

    async def get_application_deployments(self, app_uuid: str) -> List[Dict[str, Any]]:
        return await self._request("GET", f"/deployments/applications/{app_uuid}")

    # --- helpers ---
    @staticmethod
    def b64_yaml(yaml_str: str) -> str:
        """Base64-encode a compose YAML string for the docker_compose_raw field."""
        return base64.b64encode(yaml_str.encode("utf-8")).decode("ascii")
