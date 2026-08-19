import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Layout } from "../components/Layout";
import { api, type EnvVar, type Resource } from "../lib/api";
import { useQueryClient } from "@tanstack/react-query";
import ZipUploader from "../components/ZipUploader";
import {
  Button,
  Card,
  CardContent,
  Field,
  Input,
} from "../components/ui";
import {
  ArrowLeft,
  Container,
  Globe,
  Package,
  Database,
  HardDrive,
  Plus,
  X,
  type LucideIcon,
} from "lucide-react";

type Tab = "app_service" | "static_git" | "static_zip" | "postgres" | "storage";

const TABS: { id: Tab; label: string; icon: LucideIcon; desc: string }[] = [
  { id: "app_service", label: "App Service", icon: Container, desc: "Run a Docker image" },
  { id: "static_git", label: "Static Site (Git)", icon: Globe, desc: "Deploy from a Git repo" },
  { id: "static_zip", label: "Static Site (Zip)", icon: Package, desc: "Upload a zip" },
  { id: "postgres", label: "Postgres DB", icon: Database, desc: "Managed Postgres" },
  { id: "storage", label: "Blob Storage", icon: HardDrive, desc: "S3-compatible storage" },
];

export default function NewResource() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [tab, setTab] = useState<Tab>("app_service");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function onSuccess(resourceId: string, credentials?: Resource["credentials"]) {
    qc.invalidateQueries({ queryKey: ["resources"] });
    // Pass one-time credentials (DB/storage) through router state so the
    // detail page can show them on first load — they aren't available via
    // GET /resources/{id} (the backend never persists them in plaintext).
    navigate(
      `/resources/${resourceId}`,
      credentials ? { state: { credentials } } : undefined
    );
  }

  return (
    <Layout>
      <div className="mb-8 space-y-2">
        <Link
          to={`/projects/${projectId}`}
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft size={14} />
          Back to project
        </Link>
        <h1 className="text-2xl font-bold tracking-tight">New resource</h1>
        <p className="text-sm text-muted-foreground">
          Choose what you want to deploy.
        </p>
      </div>

      {/* Tabs */}
      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {TABS.map((t) => {
          const active = tab === t.id;
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => {
                setTab(t.id);
                setError(null);
              }}
              className={`group flex flex-col items-start gap-2 rounded-lg border p-4 text-left transition-all duration-200 ${
                active
                  ? "border-primary/50 bg-primary/10 shadow-glow"
                  : "border-border bg-card hover:border-primary/30 hover:bg-accent/40"
              }`}
            >
              <span
                className={`grid h-9 w-9 place-items-center rounded-lg transition-colors ${
                  active
                    ? "brand-gradient text-white"
                    : "bg-muted text-muted-foreground group-hover:text-primary"
                }`}
              >
                <Icon size={18} />
              </span>
              <div>
                <p
                  className={`text-sm font-semibold ${
                    active ? "text-foreground" : "text-foreground"
                  }`}
                >
                  {t.label}
                </p>
                <p className="text-xs text-muted-foreground">{t.desc}</p>
              </div>
            </button>
          );
        })}
      </div>

      {error && (
        <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </div>
      )}

      <Card className="max-w-2xl">
        <CardContent>
          {tab === "app_service" && (
            <AppServiceForm
              projectId={projectId!}
              busy={busy}
              setBusy={setBusy}
              setError={setError}
              onSuccess={onSuccess}
            />
          )}
          {tab === "static_git" && (
            <StaticGitForm
              projectId={projectId!}
              busy={busy}
              setBusy={setBusy}
              setError={setError}
              onSuccess={onSuccess}
            />
          )}
          {tab === "static_zip" && (
            <ZipUploader
              projectId={projectId!}
              onSuccess={onSuccess}
              onError={setError}
            />
          )}
          {tab === "postgres" && (
            <PostgresForm
              projectId={projectId!}
              busy={busy}
              setBusy={setBusy}
              setError={setError}
              onSuccess={onSuccess}
            />
          )}
          {tab === "storage" && (
            <StorageForm
              projectId={projectId!}
              busy={busy}
              setBusy={setBusy}
              setError={setError}
              onSuccess={onSuccess}
            />
          )}
        </CardContent>
      </Card>
    </Layout>
  );
}

// --- Shared form primitives ---
const inputCls = "";

function EnvVarEditor({
  envs,
  setEnvs,
}: {
  envs: EnvVar[];
  setEnvs: (e: EnvVar[]) => void;
}) {
  return (
    <div className="flex flex-col gap-2">
      {envs.map((e, i) => (
        <div key={i} className="flex gap-2">
          <Input
            value={e.key}
            onChange={(ev) => {
              const next = [...envs];
              next[i] = { ...next[i], key: ev.target.value };
              setEnvs(next);
            }}
            placeholder="KEY"
            className="w-40 font-mono"
          />
          <Input
            value={e.value}
            onChange={(ev) => {
              const next = [...envs];
              next[i] = { ...next[i], value: ev.target.value };
              setEnvs(next);
            }}
            placeholder="value"
            className="flex-1 font-mono"
          />
          <Button
            variant="destructive"
            size="icon"
            onClick={() => setEnvs(envs.filter((_, j) => j !== i))}
          >
            <X size={14} />
          </Button>
        </div>
      ))}
      <Button
        variant="outline"
        size="sm"
        onClick={() => setEnvs([...envs, { key: "", value: "" }])}
        className="self-start"
      >
        <Plus size={13} />
        Add env var
      </Button>
    </div>
  );
}

// --- App Service ---
function AppServiceForm({
  projectId,
  busy,
  setBusy,
  setError,
  onSuccess,
}: {
  projectId: string;
  busy: boolean;
  setBusy: (b: boolean) => void;
  setError: (e: string | null) => void;
  onSuccess: (id: string) => void;
}) {
  const [name, setName] = useState("");
  const [imageName, setImageName] = useState("");
  const [imageTag, setImageTag] = useState("latest");
  const [ports, setPorts] = useState("80");
  const [envs, setEnvs] = useState<EnvVar[]>([]);
  const [customDomain, setCustomDomain] = useState("");

  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          const r = await api.appServices.create(projectId, {
            name,
            image_name: imageName,
            image_tag: imageTag,
            ports_exposes: ports,
            env_vars: envs.filter((e) => e.key),
            custom_domain: customDomain || undefined,
          });
          onSuccess(r.id);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Failed");
        } finally {
          setBusy(false);
        }
      }}
      className="flex flex-col gap-4"
    >
      <Field label="Name">
        <Input
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          className={inputCls}
        />
      </Field>
      <Field label="Docker image" hint="e.g. nginx, or registry.cloud.itsyahya.me/simplicloud/myapp">
        <Input
          value={imageName}
          onChange={(e) => setImageName(e.target.value)}
          required
          placeholder="nginx"
        />
      </Field>
      <Field label="Image tag">
        <Input value={imageTag} onChange={(e) => setImageTag(e.target.value)} />
      </Field>
      <Field label="Container port(s)" hint="Internal port(s) the container listens on, comma-separated">
        <Input value={ports} onChange={(e) => setPorts(e.target.value)} />
      </Field>
      <Field label="Environment variables">
        <EnvVarEditor envs={envs} setEnvs={setEnvs} />
      </Field>
      <Field label="Custom domain (optional)" hint="Leave blank to auto-generate a subdomain">
        <Input
          value={customDomain}
          onChange={(e) => setCustomDomain(e.target.value)}
          placeholder="myapp.com"
        />
      </Field>
      <Button type="submit" disabled={busy} className="self-start">
        {busy ? "Creating…" : "Create app service"}
      </Button>
      <p className="text-xs text-muted-foreground">
        Note: private images must be hosted on CampusCloud Pro's own registry for now.
      </p>
    </form>
  );
}

// --- Static Site (Git) ---
function StaticGitForm({
  projectId,
  busy,
  setBusy,
  setError,
  onSuccess,
}: {
  projectId: string;
  busy: boolean;
  setBusy: (b: boolean) => void;
  setError: (e: string | null) => void;
  onSuccess: (id: string) => void;
}) {
  const [name, setName] = useState("");
  const [repo, setRepo] = useState("");
  const [branch, setBranch] = useState("main");
  const [publishDir, setPublishDir] = useState("");
  const [isSpa, setIsSpa] = useState(false);
  const [customDomain, setCustomDomain] = useState("");

  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          const r = await api.staticSites.createGit(projectId, {
            name,
            git_repository: repo,
            git_branch: branch,
            publish_directory: publishDir || undefined,
            is_spa: isSpa,
            custom_domain: customDomain || undefined,
          });
          onSuccess(r.id);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Failed");
        } finally {
          setBusy(false);
        }
      }}
      className="flex flex-col gap-4"
    >
      <Field label="Name">
        <Input value={name} onChange={(e) => setName(e.target.value)} required />
      </Field>
      <Field label="Git repository URL" hint="e.g. https://github.com/user/repo">
        <Input
          value={repo}
          onChange={(e) => setRepo(e.target.value)}
          required
          placeholder="https://github.com/user/repo"
        />
      </Field>
      <Field label="Branch">
        <Input value={branch} onChange={(e) => setBranch(e.target.value)} />
      </Field>
      <Field label="Publish directory (optional)" hint="e.g. dist or build, if a build step is needed">
        <Input value={publishDir} onChange={(e) => setPublishDir(e.target.value)} />
      </Field>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={isSpa}
          onChange={(e) => setIsSpa(e.target.checked)}
          className="h-4 w-4 rounded border-border accent-[hsl(var(--primary))]"
        />
        SPA mode (fall back to index.html for client-side routing)
      </label>
      <Field label="Custom domain (optional)">
        <Input
          value={customDomain}
          onChange={(e) => setCustomDomain(e.target.value)}
        />
      </Field>
      <Button type="submit" disabled={busy} className="self-start">
        {busy ? "Deploying…" : "Deploy static site"}
      </Button>
    </form>
  );
}

// --- Postgres ---
function PostgresForm({
  projectId,
  busy,
  setBusy,
  setError,
  onSuccess,
}: {
  projectId: string;
  busy: boolean;
  setBusy: (b: boolean) => void;
  setError: (e: string | null) => void;
  onSuccess: (id: string, credentials?: Resource["credentials"]) => void;
}) {
  const [name, setName] = useState("");
  const [publicPort, setPublicPort] = useState("");

  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          const r = await api.databases.createPostgres(projectId, {
            name,
            public_port: publicPort ? Number(publicPort) : undefined,
          });
          onSuccess(r.id, r.credentials);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Failed");
        } finally {
          setBusy(false);
        }
      }}
      className="flex flex-col gap-4"
    >
      <Field label="Name">
        <Input value={name} onChange={(e) => setName(e.target.value)} required />
      </Field>
      <Field label="Public port (optional)" hint="Auto-assigned in 9000-9100 if omitted">
        <Input
          type="number"
          min={9000}
          max={9100}
          value={publicPort}
          onChange={(e) => setPublicPort(e.target.value)}
        />
      </Field>
      <p className="text-xs text-muted-foreground">
        Credentials are generated for you and shown once on the resource page. The DB is
        publicly exposed (with strong generated credentials) so it's reachable from any app.
      </p>
      <Button type="submit" disabled={busy} className="self-start">
        {busy ? "Creating…" : "Create Postgres DB"}
      </Button>
    </form>
  );
}

// --- Storage ---
function StorageForm({
  projectId,
  busy,
  setBusy,
  setError,
  onSuccess,
}: {
  projectId: string;
  busy: boolean;
  setBusy: (b: boolean) => void;
  setError: (e: string | null) => void;
  onSuccess: (id: string, credentials?: Resource["credentials"]) => void;
}) {
  const [name, setName] = useState("");
  const [customDomain, setCustomDomain] = useState("");

  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          const r = await api.storage.create(projectId, {
            name,
            custom_domain: customDomain || undefined,
          });
          onSuccess(r.id, r.credentials);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Failed");
        } finally {
          setBusy(false);
        }
      }}
      className="flex flex-col gap-4"
    >
      <Field label="Name">
        <Input value={name} onChange={(e) => setName(e.target.value)} required />
      </Field>
      <Field label="Custom domain (optional)">
        <Input
          value={customDomain}
          onChange={(e) => setCustomDomain(e.target.value)}
        />
      </Field>
      <p className="text-xs text-muted-foreground">
        MinIO S3-compatible API (no console). Access keys are generated and shown once.
        Use any S3 SDK with the endpoint URL.
      </p>
      <Button type="submit" disabled={busy} className="self-start">
        {busy ? "Creating…" : "Create blob storage"}
      </Button>
    </form>
  );
}
