import { useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { Layout, StatusBadge } from "../components/Layout";
import {
  useResource,
  useDeleteResource,
  useLifecycle,
  useEnvs,
  useReplaceEnvs,
  useDeployments,
} from "../hooks/useResources";
import { type Resource } from "../lib/api";
import {
  RESOURCE_TYPE_LABELS,
  resourceIcon,
  formatDate,
  formatRelative,
} from "../lib/utils";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
} from "../components/ui";
import {
  ArrowLeft,
  Play,
  Square,
  RotateCw,
  RefreshCw,
  Trash2,
  ExternalLink,
  Eye,
  EyeOff,
  Copy,
  Check,
  Plus,
  X,
  KeyRound,
  Globe,
  Rocket,
  Cpu,
  Clock,
  CheckCircle2,
  XCircle,
  Loader2,
} from "lucide-react";

export default function ResourceDetail() {
  const { resourceId } = useParams();
  const { data: resource, isLoading } = useResource(resourceId);
  const deleteResource = useDeleteResource();
  const lifecycle = useLifecycle();
  const [showCreds, setShowCreds] = useState(true);

  // One-time credentials (DB/storage) are passed via router state from the
  // creation flow — the backend never persists them in plaintext, so GET
  // /resources/{id} can't return them. They're only available right after
  // creation, on this first page load.
  const location = useLocation();
  const initialCredentials =
    (location.state as { credentials?: Resource["credentials"] } | null)
      ?.credentials ?? null;

  if (isLoading)
    return (
      <Layout>
        <p className="text-muted-foreground">Loading…</p>
      </Layout>
    );
  if (!resource)
    return (
      <Layout>
        <p>Resource not found.</p>
      </Layout>
    );

  const isApp = resource.coolify_resource_kind === "application";
  const hasCredentials = !!(resource.credentials || initialCredentials);
  // Prefer the (one-time) credentials from router state; fall back to any on the resource.
  const credsResource = initialCredentials
    ? { ...resource, credentials: initialCredentials }
    : resource;
  const Icon = resourceIcon(resource.type);

  return (
    <Layout>
      <div className="mb-8 space-y-3">
        <Link
          to={`/projects/${resource.project_id}`}
          className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft size={14} />
          Back to project
        </Link>
        <div className="flex flex-wrap items-center gap-4">
          <span className="grid h-12 w-12 place-items-center rounded-xl bg-primary/15 text-primary">
            <Icon size={22} />
          </span>
          <div className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-2xl font-bold tracking-tight">{resource.name}</h1>
              <StatusBadge status={resource.status} />
            </div>
            <p className="text-sm text-muted-foreground">
              {RESOURCE_TYPE_LABELS[resource.type] || resource.type}
            </p>
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Domain & lifecycle */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Globe size={15} className="text-primary" />
              Domain & status
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {resource.domain ? (
              <a
                href={resource.domain}
                target="_blank"
                rel="noreferrer"
                className="group inline-flex items-center gap-2 rounded-md border border-border bg-muted/40 px-3 py-2 text-sm text-info transition-colors hover:border-info/40 hover:bg-info/10"
              >
                <ExternalLink size={14} />
                {resource.domain.replace(/^https?:\/\//, "")}
              </a>
            ) : (
              <p className="text-sm text-muted-foreground">
                No domain (this resource type doesn't use one).
              </p>
            )}
            <div className="flex flex-wrap gap-2 border-t border-border/70 pt-4">
              <Button
                variant="outline"
                size="sm"
                onClick={() => lifecycle.mutate({ id: resource.id, action: "start" })}
                disabled={lifecycle.isPending}
              >
                <Play size={13} />
                Start
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => lifecycle.mutate({ id: resource.id, action: "stop" })}
                disabled={lifecycle.isPending}
              >
                <Square size={13} />
                Stop
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => lifecycle.mutate({ id: resource.id, action: "restart" })}
                disabled={lifecycle.isPending}
              >
                <RotateCw size={13} />
                Restart
              </Button>
              {isApp && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => lifecycle.mutate({ id: resource.id, action: "redeploy" })}
                  disabled={lifecycle.isPending}
                >
                  <RefreshCw size={13} />
                  Redeploy
                </Button>
              )}
              <Button
                variant="destructive"
                size="sm"
                onClick={() => {
                  if (confirm(`Delete "${resource.name}"? This cannot be undone.`)) {
                    deleteResource.mutate(resource.id, {
                      onSuccess: () => window.history.back(),
                    });
                  }
                }}
                className="ml-auto"
              >
                <Trash2 size={13} />
                Delete
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Credentials (shown once) */}
        {hasCredentials && (
          <Card className="border-warning/30">
            <CardHeader>
              <CardTitle className="flex items-center justify-between">
                <span className="flex items-center gap-2">
                  <KeyRound size={15} className="text-warning" />
                  Credentials (shown once)
                </span>
                <button
                  onClick={() => setShowCreds((s) => !s)}
                  className="inline-flex items-center gap-1 text-xs font-normal text-muted-foreground hover:text-foreground"
                >
                  {showCreds ? <EyeOff size={13} /> : <Eye size={13} />}
                  {showCreds ? "Hide" : "Show"}
                </button>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {showCreds && <CredentialsPanel resource={credsResource} />}
              <p className="text-xs text-muted-foreground">
                Copy these now — they won't be shown again.
              </p>
            </CardContent>
          </Card>
        )}

        {/* Env vars (applications only) */}
        {isApp && <EnvVarPanel resourceId={resource.id} />}

        {/* Deployments — only rendered when there are deployments */}
        <DeploymentsPanel resourceId={resource.id} />
      </div>
    </Layout>
  );
}

function CredentialsPanel({ resource }: { resource: any }) {
  const c = resource.credentials;
  if (!c) return null;
  return (
    <div className="flex flex-col gap-2 text-sm">
      {c.connection_string && (
        <CopyRow label="Connection string" value={c.connection_string} mono />
      )}
      {c.endpoint && <CopyRow label="S3 endpoint" value={c.endpoint} />}
      {c.access_key && <CopyRow label="Access key" value={c.access_key} mono />}
      {c.secret_key && <CopyRow label="Secret key" value={c.secret_key} mono />}
      {c.user && <CopyRow label="User" value={c.user} mono />}
      {c.password && <CopyRow label="Password" value={c.password} mono />}
      {c.db && <CopyRow label="Database" value={c.db} mono />}
      {c.host && <CopyRow label="Host" value={c.host} mono />}
      {c.port && <CopyRow label="Port" value={String(c.port)} mono />}
    </div>
  );
}

function CopyRow({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex items-center gap-2">
      <span className="w-36 shrink-0 text-xs text-muted-foreground">{label}</span>
      <code
        className={`flex-1 truncate rounded bg-muted px-2 py-1 text-xs ${
          mono ? "font-mono" : ""
        }`}
      >
        {value}
      </code>
      <button
        onClick={() => {
          navigator.clipboard.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
        className="inline-flex h-7 w-7 items-center justify-center rounded border border-border text-muted-foreground transition-colors hover:bg-accent/60 hover:text-foreground"
        title="Copy"
      >
        {copied ? (
          <Check size={13} className="text-success" />
        ) : (
          <Copy size={13} />
        )}
      </button>
    </div>
  );
}

function EnvVarPanel({ resourceId }: { resourceId: string }) {
  const { data: envs, isLoading } = useEnvs(resourceId);
  const replaceEnvs = useReplaceEnvs(resourceId);
  const [draft, setDraft] = useState<{ key: string; value: string }[] | null>(null);

  if (isLoading)
    return (
      <Card>
        <CardContent className="text-sm text-muted-foreground">
          Loading env vars…
        </CardContent>
      </Card>
    );

  const current = draft ?? (envs || []).map((e) => ({ key: e.key, value: e.value }));

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Cpu size={15} className="text-primary" />
          Environment variables
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-col gap-2">
          {current.map((e, i) => (
            <div key={i} className="flex gap-2">
              <Input
                value={e.key}
                onChange={(ev) => {
                  const next = [...current];
                  next[i] = { ...next[i], key: ev.target.value };
                  setDraft(next);
                }}
                placeholder="KEY"
                className="w-40 font-mono"
              />
              <Input
                value={e.value}
                onChange={(ev) => {
                  const next = [...current];
                  next[i] = { ...next[i], value: ev.target.value };
                  setDraft(next);
                }}
                placeholder="value"
                className="flex-1 font-mono"
              />
              <Button
                variant="destructive"
                size="icon"
                onClick={() => setDraft(current.filter((_, j) => j !== i))}
              >
                <X size={14} />
              </Button>
            </div>
          ))}
          <Button
            variant="outline"
            size="sm"
            onClick={() => setDraft([...current, { key: "", value: "" }])}
            className="self-start"
          >
            <Plus size={13} />
            Add variable
          </Button>
        </div>
        <Button
          onClick={() => {
            replaceEnvs.mutate(current.filter((e) => e.key), {
              onSuccess: () => setDraft(null),
            });
          }}
          disabled={replaceEnvs.isPending || draft === null}
          size="sm"
        >
          {replaceEnvs.isPending ? "Saving…" : "Save env vars"}
        </Button>
      </CardContent>
    </Card>
  );
}

function DeploymentsPanel({ resourceId }: { resourceId: string }) {
  const { data: deployments } = useDeployments(resourceId);
  // Only render this panel when there are actual deployments — avoids the
  // unused "No deployments yet." placeholder on every fresh resource.
  if (!deployments || deployments.length === 0) return null;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Rocket size={15} className="text-primary" />
          Recent deployments
        </CardTitle>
      </CardHeader>
      <CardContent>
        <ul className="flex flex-col gap-2">
          {deployments.map((d) => (
            <li
              key={d.id}
              className="flex items-center justify-between gap-3 rounded-md border border-border bg-muted/30 px-3 py-2 text-sm"
            >
              <span className="inline-flex items-center gap-2 font-mono text-xs text-muted-foreground">
                {d.status === "success" ? (
                  <CheckCircle2 size={14} className="text-success" />
                ) : d.status === "failed" ? (
                  <XCircle size={14} className="text-destructive" />
                ) : (
                  <Loader2 size={14} className="animate-spin text-info" />
                )}
                {d.coolify_deployment_uuid?.slice(0, 8) || "—"}
              </span>
              <StatusBadge status={d.status} />
              <span
                className="inline-flex items-center gap-1 text-xs text-muted-foreground"
                title={formatDate(d.triggered_at)}
              >
                <Clock size={12} />
                {formatRelative(d.triggered_at)}
              </span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
