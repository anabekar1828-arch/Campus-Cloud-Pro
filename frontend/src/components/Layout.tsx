import { Link, useNavigate } from "react-router-dom";
import { useAuth, useLogout } from "../hooks/useAuth";
import { cn, statusTone, isStatusActive } from "../lib/utils";
import { Logo } from "./Logo";
import { Badge } from "./ui";
import { LogOut, User as UserIcon } from "lucide-react";

export function StatusBadge({ status }: { status: string }) {
  const tone = statusTone(status);
  return (
    <Badge tone={tone} dot pulse={isStatusActive(status)}>
      {status.replace("_", " ")}
    </Badge>
  );
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { data } = useAuth();
  const logout = useLogout();
  const navigate = useNavigate();
  const user = data?.user;

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-40 border-b border-border/70 glass">
        <div className="container flex h-16 items-center justify-between gap-4">
          <Logo />

          {user ? (
            <div className="flex items-center gap-3">
              <div className="hidden items-center gap-2.5 sm:flex">
                {user.avatar_url ? (
                  <img
                    src={user.avatar_url}
                    alt=""
                    className="h-8 w-8 rounded-full border border-border object-cover"
                    referrerPolicy="no-referrer"
                  />
                ) : (
                  <span className="grid h-8 w-8 place-items-center rounded-full border border-border bg-muted text-muted-foreground">
                    <UserIcon size={15} />
                  </span>
                )}
                <div className="flex flex-col leading-tight">
                  <span className="max-w-[200px] truncate text-sm font-medium">
                    {user.name || user.email.split("@")[0]}
                  </span>
                  <span className="max-w-[200px] truncate text-xs text-muted-foreground">
                    {user.email}
                  </span>
                </div>
              </div>
              <button
                onClick={() => {
                  logout.mutate();
                  navigate("/login");
                }}
                title="Sign out"
                className={cn(
                  "inline-flex h-9 items-center gap-1.5 rounded-md border border-border px-3 text-sm text-muted-foreground transition-colors",
                  "hover:border-destructive/40 hover:bg-destructive/10 hover:text-destructive"
                )}
              >
                <LogOut size={15} />
                <span className="hidden sm:inline">Sign out</span>
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              className="text-sm text-muted-foreground hover:text-foreground"
            >
              Sign in
            </Link>
          )}
        </div>
      </header>
      <main className="container py-8 animate-in-fade">{children}</main>
      <footer className="container py-8 text-center text-xs text-muted-foreground/70">
        CampusCloud Pro · Deploy anything, simply.
      </footer>
    </div>
  );
}
