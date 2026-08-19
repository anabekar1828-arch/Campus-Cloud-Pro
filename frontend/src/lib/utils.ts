import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import {
  Globe,
  Package,
  Container,
  Database,
  HardDrive,
  type LucideIcon,
} from "lucide-react";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function formatRelative(iso: string): string {
  try {
    const d = new Date(iso);
    const diff = (Date.now() - d.getTime()) / 1000;
    const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });
    if (Math.abs(diff) < 60) return rtf.format(-Math.round(diff), "second");
    if (Math.abs(diff) < 3600) return rtf.format(-Math.round(diff / 60), "minute");
    if (Math.abs(diff) < 86400) return rtf.format(-Math.round(diff / 3600), "hour");
    if (Math.abs(diff) < 2592000) return rtf.format(-Math.round(diff / 86400), "day");
    return formatDate(iso);
  } catch {
    return iso;
  }
}

export const RESOURCE_TYPE_LABELS: Record<string, string> = {
  static_site_git: "Static Site (Git)",
  static_site_zip: "Static Site (Zip)",
  app_service: "App Service",
  postgres_db: "Postgres DB",
  blob_storage: "Blob Storage",
};

export const RESOURCE_TYPE_ICONS: Record<string, LucideIcon> = {
  static_site_git: Globe,
  static_site_zip: Package,
  app_service: Container,
  postgres_db: Database,
  blob_storage: HardDrive,
};

export function resourceIcon(type: string): LucideIcon {
  return RESOURCE_TYPE_ICONS[type] || Container;
}

export function statusTone(
  status: string
): "neutral" | "primary" | "success" | "warning" | "danger" | "info" {
  switch (status) {
    case "running":
    case "success":
      return "success";
    case "creating":
    case "queued":
    case "in_progress":
      return "info";
    case "deleting":
      return "warning";
    case "failed":
      return "danger";
    case "stopped":
    default:
      return "neutral";
  }
}

export function isStatusActive(status: string): boolean {
  return (
    status === "creating" ||
    status === "deleting" ||
    status === "queued" ||
    status === "in_progress"
  );
}
