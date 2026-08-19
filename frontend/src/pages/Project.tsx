import { Link, useParams } from "react-router-dom";
import { Layout, StatusBadge } from "../components/Layout";
import { useProject } from "../hooks/useProjects";
import { useResources } from "../hooks/useResources";
import {
  RESOURCE_TYPE_LABELS,
  resourceIcon,
  formatRelative,
} from "../lib/utils";
import {
  Button,
  EmptyState,
  Skeleton,
} from "../components/ui";
import {
  ArrowLeft,
  Plus,
  FolderGit2,
  ExternalLink,
  Boxes,
  Calendar,
} from "lucide-react";

export default function Project() {
  const { projectId } = useParams();
  const { data: project } = useProject(projectId);
  const { data: resources, isLoading } = useResources(projectId);

  return (
    <Layout>
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-2">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground"
          >
            <ArrowLeft size={14} />
            Projects
          </Link>
          <div className="flex items-center gap-3">
            <span className="grid h-11 w-11 place-items-center rounded-xl bg-primary/15 text-primary">
              <FolderGit2 size={20} />
            </span>
            <div>
              <h1 className="text-2xl font-bold tracking-tight">
                {project?.name || <Skeleton className="h-7 w-40" />}
              </h1>
              <p className="text-sm text-muted-foreground">
                env: {project?.coolify_environment_name || "…"}
              </p>
            </div>
          </div>
        </div>
        <Link to={`/projects/${projectId}/new`}>
          <Button>
            <Plus size={16} />
            New resource
          </Button>
        </Link>
      </div>

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-32 w-full" />
          ))}
        </div>
      ) : resources && resources.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {resources.map((r) => {
            const Icon = resourceIcon(r.type);
            return (
              <Link
                key={r.id}
                to={`/resources/${r.id}`}
                className="group relative flex flex-col gap-3 rounded-lg border border-border bg-card p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-glow"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <span className="grid h-10 w-10 place-items-center rounded-lg bg-muted text-foreground transition-colors group-hover:bg-primary/15 group-hover:text-primary">
                      <Icon size={18} />
                    </span>
                    <div className="min-w-0">
                      <h3 className="truncate font-semibold leading-tight group-hover:text-primary">
                        {r.name}
                      </h3>
                      <p className="text-xs text-muted-foreground">
                        {RESOURCE_TYPE_LABELS[r.type] || r.type}
                      </p>
                    </div>
                  </div>
                  <StatusBadge status={r.status} />
                </div>

                <div className="flex flex-col gap-1.5 text-xs text-muted-foreground">
                  {r.domain ? (
                    <span className="inline-flex items-center gap-1.5 truncate">
                      <ExternalLink size={12} className="shrink-0" />
                      <a
                        href={r.domain}
                        target="_blank"
                        rel="noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="truncate text-info hover:underline"
                      >
                        {r.domain.replace(/^https?:\/\//, "")}
                      </a>
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-muted-foreground/70">
                      <ExternalLink size={12} />
                      No domain
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1.5">
                    <Calendar size={12} />
                    Created {formatRelative(r.created_at)}
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      ) : (
        <EmptyState
          icon={<Boxes size={22} />}
          title="No resources yet"
          description="Deploy a static site, app service, database or storage bucket."
          action={
            <Link to={`/projects/${projectId}/new`}>
              <Button>
                <Plus size={16} />
                Create your first resource
              </Button>
            </Link>
          }
        />
      )}
    </Layout>
  );
}
