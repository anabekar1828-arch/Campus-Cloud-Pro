import { useState } from "react";
import { Link } from "react-router-dom";
import { Layout } from "../components/Layout";
import { useProjects, useCreateProject, useDeleteProject } from "../hooks/useProjects";
import {
  Button,
  Card,
  CardContent,
  EmptyState,
  Field,
  Input,
  Skeleton,
} from "../components/ui";
import {
  Plus,
  FolderGit2,
  Trash2,
  ArrowRight,
  Layers,
  Boxes,
  ChevronRight,
} from "lucide-react";

export default function Dashboard() {
  const { data: projects, isLoading } = useProjects();
  const createProject = useCreateProject();
  const deleteProject = useDeleteProject();
  const [name, setName] = useState("");
  const [env, setEnv] = useState("production");
  const [showForm, setShowForm] = useState(false);

  const totalResources =
    projects?.reduce((sum, p) => sum + (p.resource_count || 0), 0) ?? 0;

  return (
    <Layout>
      {/* Hero header */}
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1.5">
          <p className="text-sm font-medium text-muted-foreground">Overview</p>
          <h1 className="text-3xl font-bold tracking-tight">Your projects</h1>
          <p className="text-sm text-muted-foreground">
            Group and manage your deployments, databases and storage.
          </p>
        </div>
        <Button onClick={() => setShowForm((s) => !s)} size="md">
          <Plus size={16} />
          New project
        </Button>
      </div>

      {/* Stats */}
      <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          icon={<FolderGit2 size={18} />}
          label="Projects"
          value={projects?.length ?? 0}
          loading={isLoading}
        />
        <StatCard
          icon={<Boxes size={18} />}
          label="Resources"
          value={totalResources}
          loading={isLoading}
        />
        <StatCard
          icon={<Layers size={18} />}
          label="Environments"
          value={new Set(projects?.map((p) => p.coolify_environment_name)).size ?? 0}
          loading={isLoading}
        />
      </div>

      {/* New project form */}
      {showForm && (
        <Card className="mb-8 animate-in-up">
          <CardContent>
            <h2 className="mb-4 text-sm font-semibold">Create a new project</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!name.trim()) return;
                createProject.mutate(
                  { name: name.trim(), env },
                  {
                    onSuccess: () => {
                      setName("");
                      setShowForm(false);
                    },
                  }
                );
              }}
              className="flex flex-wrap items-end gap-3"
            >
              <Field label="Name" className="flex-1">
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="my-project"
                  autoFocus
                />
              </Field>
              <Field label="Environment" className="w-48">
                <Input
                  value={env}
                  onChange={(e) => setEnv(e.target.value)}
                />
              </Field>
              <Button type="submit" disabled={createProject.isPending || !name.trim()}>
                {createProject.isPending ? "Creating…" : "Create project"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                onClick={() => setShowForm(false)}
              >
                Cancel
              </Button>
            </form>
            {createProject.isError && (
              <p className="mt-3 text-sm text-destructive">
                {createProject.error instanceof Error
                  ? createProject.error.message
                  : "Failed to create project."}
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {/* Projects grid */}
      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-36 w-full" />
          ))}
        </div>
      ) : projects && projects.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {projects.map((p) => (
            <Link
              key={p.id}
              to={`/projects/${p.id}`}
              className="group relative flex flex-col gap-3 rounded-lg border border-border bg-card p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-glow"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="grid h-10 w-10 place-items-center rounded-lg bg-primary/15 text-primary">
                    <FolderGit2 size={18} />
                  </span>
                  <div>
                    <h3 className="font-semibold leading-tight group-hover:text-primary">
                      {p.name}
                    </h3>
                    <p className="text-xs text-muted-foreground">
                      env: {p.coolify_environment_name}
                    </p>
                  </div>
                </div>
                <ChevronRight
                  size={18}
                  className="text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-primary"
                />
              </div>

              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-muted px-2.5 py-0.5">
                  <Boxes size={12} />
                  {p.resource_count} {p.resource_count === 1 ? "resource" : "resources"}
                </span>
              </div>

              <div className="mt-1 flex items-center gap-2 border-t border-border/70 pt-3">
                <span
                  role="button"
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    window.location.href = `/projects/${p.id}/new`;
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs text-foreground transition-colors hover:border-primary/40 hover:bg-accent/60"
                >
                  <Plus size={12} />
                  Resource
                </span>
                <button
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    if (confirm(`Delete project "${p.name}" and all its resources?`)) {
                      deleteProject.mutate(p.id);
                    }
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-border px-2.5 py-1 text-xs text-destructive transition-colors hover:border-destructive/40 hover:bg-destructive/10"
                >
                  <Trash2 size={12} />
                  Delete
                </button>
                <span className="ml-auto inline-flex items-center gap-1 text-xs text-muted-foreground group-hover:text-primary">
                  Open
                  <ArrowRight size={12} className="transition-transform group-hover:translate-x-0.5" />
                </span>
              </div>
            </Link>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={<FolderGit2 size={22} />}
          title="No projects yet"
          description="Create your first project to start deploying resources."
          action={
            <Button onClick={() => setShowForm(true)}>
              <Plus size={16} />
              Create your first project
            </Button>
          }
        />
      )}
    </Layout>
  );
}

function StatCard({
  icon,
  label,
  value,
  loading,
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  loading?: boolean;
}) {
  return (
    <Card className="overflow-hidden">
      <CardContent className="flex items-center gap-4 p-5">
        <span className="grid h-11 w-11 place-items-center rounded-xl bg-primary/15 text-primary">
          {icon}
        </span>
        <div className="flex flex-col">
          <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
            {label}
          </span>
          {loading ? (
            <Skeleton className="mt-1 h-7 w-12" />
          ) : (
            <span className="text-2xl font-bold tabular-nums">{value}</span>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
