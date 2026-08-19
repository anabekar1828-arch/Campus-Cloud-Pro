import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type Resource, type Deployment } from "../lib/api";

export function useResources(projectId?: string) {
  return useQuery({
    queryKey: ["resources", projectId],
    queryFn: () => api.resources.list(projectId),
    // Poll for status updates on in-flight resources.
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return false;
      const hasInFlight = data.some((r) => r.status === "creating" || r.status === "deleting");
      return hasInFlight ? 4000 : false;
    },
  });
}

export function useResource(id?: string) {
  return useQuery({
    queryKey: ["resource", id],
    queryFn: () => api.resources.get(id!),
    enabled: !!id,
    refetchInterval: (query) => {
      const data = query.state.data as Resource | undefined;
      if (data && (data.status === "creating" || data.status === "deleting")) return 4000;
      return false;
    },
  });
}

export function useDeleteResource() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.resources.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["resources"] });
      qc.invalidateQueries({ queryKey: ["resource"] });
    },
  });
}

export function useLifecycle() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, action }: { id: string; action: "start" | "stop" | "restart" | "redeploy" }) =>
      api.resources.lifecycle(id, action),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["resources"] });
      qc.invalidateQueries({ queryKey: ["resource"] });
    },
  });
}

export function useSetDomain() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, domain }: { id: string; domain: string }) => api.resources.setDomain(id, domain),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["resource"] }),
  });
}

export function useEnvs(resourceId?: string) {
  return useQuery({
    queryKey: ["envs", resourceId],
    queryFn: () => api.resources.listEnvs(resourceId!),
    enabled: !!resourceId,
  });
}

export function useReplaceEnvs(resourceId?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (envs: { key: string; value: string }[]) => api.resources.replaceEnvs(resourceId!, envs),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["envs", resourceId] }),
  });
}

export function useDeployments(resourceId?: string) {
  return useQuery({
    queryKey: ["deployments", resourceId],
    queryFn: () => api.resources.deployments(resourceId!),
    enabled: !!resourceId,
    refetchInterval: (query) => {
      const data = query.state.data as Deployment[] | undefined;
      if (data && data.some((d) => d.status === "queued" || d.status === "in_progress")) return 4000;
      return false;
    },
  });
}

export type { Resource, Deployment };
