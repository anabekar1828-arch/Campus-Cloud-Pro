import { Link } from "react-router-dom";
import { Cloud } from "lucide-react";
import { cn } from "../lib/utils";

export function Logo({
  className,
  withWordmark = true,
  size = "md",
}: {
  className?: string;
  withWordmark?: boolean;
  size?: "sm" | "md" | "lg";
}) {
  const box = size === "sm" ? "h-7 w-7" : size === "lg" ? "h-11 w-11" : "h-9 w-9";
  const icon = size === "sm" ? 16 : size === "lg" ? 26 : 20;
  const text =
    size === "sm" ? "text-base" : size === "lg" ? "text-2xl" : "text-lg";
  return (
    <Link
      to="/"
      className={cn("group inline-flex items-center gap-2.5", className)}
      aria-label="CampusCloud Pro home"
    >
      <span
        className={cn(
          "relative grid place-items-center rounded-xl brand-gradient shadow-glow transition-transform duration-300 group-hover:scale-105",
          box
        )}
      >
        <Cloud
          width={icon}
          height={icon}
          className="text-white drop-shadow"
          strokeWidth={2.4}
        />
      </span>
      {withWordmark && (
        <span className={cn("font-bold tracking-tight", text)}>
          <span className="brand-text">Campus </span>
          <span className="text-foreground">Cloud Pro</span>
        </span>
      )}
    </Link>
  );
}
