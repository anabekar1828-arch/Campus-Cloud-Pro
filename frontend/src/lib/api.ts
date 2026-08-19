// API client — all requests go through here. Session lives in the httpOnly cookie,
// so we use `credentials: "include"` on every call. Nothing sensitive in client storage.

const BASE = import.meta.env.VITE_API_BASE_URL || "";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const isForm = init.body instanceof FormData;
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      ...(init.headers || {}),
      ...(isForm ? {} : { "Content-Type": "application/json" }),
    },
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      detail = body.detail || body.message || detail;
    } catch {
      // non-JSON error
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

// --- Types ---
export type ResourceType =
  | "static_site_git"
  | "static_site_zip"
  | "app_service"
  | "postgres_db"
  | "blob_storage";

export type ResourceStatus = "creating" | "running" | "stopped" | "failed" | "deleting";
export type DeploymentStatus = "queued" | "in_progress" | "success" | "failed";

export interface User {
  id: string;
  email: string;
  name?: string | null;
  avatar_url?: string | null;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  coolify_environment_name: string;
  created_at: string;
  resource_count: number;
}

export interface Resource {
  id: string;
  project_id: string;
  type: ResourceType;
  name: string;
  coolify_resource_uuid?: string | null;
  coolify_resource_kind?: string | null;
  domain?: string | null;
  status: ResourceStatus;
  config?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
  // Present once at creation time for DB/storage resources.
  credentials?: {
    connection_string?: string;
    user?: string;
    password?: string;
    db?: string;
    host?: string;
    port?: number | null;
    endpoint?: string;
    access_key?: string;
    secret_key?: string;
  };
}

export interface Deployment {
  id: string;
  resource_id: string;
  coolify_deployment_uuid?: string | null;
  status: DeploymentStatus;
  triggered_at: string;
  finished_at?: string | null;
}

export interface EnvVar {
  key: string;
  value: string;
  is_shown_once?: boolean | null;
}

// --- Auth ---
export const api = {
  auth: {
    google: (credential: string) =>
      request<{ ok: boolean; user: User }>("/auth/google", {
        method: "POST",
        body: JSON.stringify({ credential }),
      }),
    logout: () => request<{ ok: boolean }>("/auth/logout", { method: "POST" }),
    me: () => request<{ authenticated: boolean; user: User | null }>("/auth/me"),
  },

  projects: {
    list: () => request<Project[]>("/projects"),
    create: (name: string, env = "production") =>
      request<Project>("/projects", {
        method: "POST",
        body: JSON.stringify({ name, coolify_environment_name: env }),
      }),
    get: (id: string) => request<Project>(`/projects/${id}`),
    delete: (id: string) => request<void>(`/projects/${id}`, { method: "DELETE" }),
  },

  resources: {
    list: (projectId?: string) =>
      request<Resource[]>(`/resources${projectId ? `?project_id=${projectId}` : ""}`),
    get: (id: string) => request<Resource>(`/resources/${id}`),
    delete: (id: string) => request<void>(`/resources/${id}`, { method: "DELETE" }),
    lifecycle: (id: string, action: "start" | "stop" | "restart" | "redeploy") =>
      request<Resource>(`/resources/${id}/lifecycle`, {
        method: "POST",
        body: JSON.stringify({ action }),
      }),
    setDomain: (id: string, domain: string) =>
      request<Resource>(`/resources/${id}/domain`, {
        method: "POST",
        body: JSON.stringify({ domain }),
      }),
    listEnvs: (id: string) => request<EnvVar[]>(`/resources/${id}/envs`),
    replaceEnvs: (id: string, envs: EnvVar[]) =>
      request<EnvVar[]>(`/resources/${id}/envs`, {
        method: "PUT",
        body: JSON.stringify(envs),
      }),
    deployments: (id: string) => request<Deployment[]>(`/resources/${id}/deployments`),
  },

  appServices: {
    create: (
      projectId: string,
      data: {
        name: string;
        image_name: string;
        image_tag: string;
        ports_exposes: string;
        env_vars: EnvVar[];
        custom_domain?: string;
      }
    ) =>
      request<Resource>(`/app-services?project_id=${projectId}`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },

  staticSites: {
    createGit: (
      projectId: string,
      data: {
        name: string;
        git_repository: string;
        git_branch: string;
        publish_directory?: string;
        is_spa: boolean;
        custom_domain?: string;
      }
    ) =>
      request<Resource>(`/static-sites/git?project_id=${projectId}`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
    createZip: (
      projectId: string,
      data: { name: string; spa_mode: boolean; custom_domain?: string },
      file: File,
      onProgress?: (pct: number) => void
    ) =>
      new Promise<Resource>((resolve, reject) => {
        const form = new FormData();
        form.append("name", data.name);
        form.append("spa_mode", String(data.spa_mode));
        if (data.custom_domain) form.append("custom_domain", data.custom_domain);
        form.append("file", file);
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${BASE}/static-sites/zip?project_id=${projectId}`);
        xhr.withCredentials = true;
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable && onProgress) onProgress(Math.round((e.loaded / e.total) * 100));
        };
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(JSON.parse(xhr.responseText) as Resource);
          } else {
            let detail = `${xhr.status} ${xhr.statusText}`;
            try {
              detail = JSON.parse(xhr.responseText).detail || detail;
            } catch {
              /* ignore */
            }
            reject(new Error(detail));
          }
        };
        xhr.onerror = () => reject(new Error("Network error during upload"));
        xhr.send(form);
      }),
  },

  databases: {
    createPostgres: (projectId: string, data: { name: string; public_port?: number }) =>
      request<Resource>(`/databases/postgres?project_id=${projectId}`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },

  storage: {
    create: (projectId: string, data: { name: string; custom_domain?: string }) =>
      request<Resource>(`/storage?project_id=${projectId}`, {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },

  deployments: {
    list: () => request<Deployment[]>("/deployments"),
    refresh: (id: string) => request<Deployment>(`/deployments/${id}/refresh`, { method: "POST" }),
  },
};
