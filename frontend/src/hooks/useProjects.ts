import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type Project } from "../lib/api";

export function useProjects() {
  return useQuery({ queryKey: ["projects"], queryFn: api.projects.list });
}

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ name, env }: { name: string; env?: string }) => api.projects.create(name, env),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects"] }),
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.projects.delete(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["projects"] });
      qc.invalidateQueries({ queryKey: ["resources"] });
    },
  });
}

export function useProject(id?: string) {
  return useQuery({
    queryKey: ["project", id],
    queryFn: () => api.projects.get(id!),
    enabled: !!id,
  });
}

export type { Project };
