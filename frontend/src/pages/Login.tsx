import { useState } from "react";
import { useGoogleLogin } from "../hooks/useAuth";
import { GoogleLogin } from "@react-oauth/google";
import { useNavigate, useLocation } from "react-router-dom";
import { Logo } from "../components/Logo";
import {
  Globe,
  Container,
  Database,
  HardDrive,
  ShieldCheck,
  Zap,
} from "lucide-react";

const FEATURES = [
  { icon: Globe, label: "Static sites" },
  { icon: Container, label: "App services" },
  { icon: Database, label: "Postgres DBs" },
  { icon: HardDrive, label: "Blob storage" },
];

export default function Login() {
  const login = useGoogleLogin();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string })?.from || "/";
  const [err, setErr] = useState<string | null>(null);

  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden">
      {/* Decorative background */}
      <div className="pointer-events-none absolute inset-0 -z-10">
        <div className="absolute -top-40 right-0 h-[40rem] w-[40rem] rounded-full bg-primary/20 blur-[120px]" />
        <div className="absolute -bottom-40 -left-20 h-[32rem] w-[32rem] rounded-full bg-fuchsia-500/15 blur-[120px]" />
        <div
          className="absolute inset-0 opacity-[0.04]"
          style={{
            backgroundImage:
              "linear-gradient(hsl(var(--foreground)) 1px, transparent 1px), linear-gradient(90deg, hsl(var(--foreground)) 1px, transparent 1px)",
            backgroundSize: "48px 48px",
            maskImage:
              "radial-gradient(ellipse at center, black 30%, transparent 75%)",
            WebkitMaskImage:
              "radial-gradient(ellipse at center, black 30%, transparent 75%)",
          }}
        />
      </div>

      <div className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="grid w-full max-w-5xl gap-10 lg:grid-cols-2 lg:items-center">
          {/* Left: brand + pitch */}
          <div className="flex flex-col gap-8 animate-in-up">
            <Logo size="lg" />
            <div className="space-y-3">
              <h1 className="text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
                Ship to the cloud,
                <br />
                <span className="brand-text">simply.</span>
              </h1>
              <p className="max-w-md text-base text-muted-foreground">
                Deploy static sites, app services, databases and storage in
                seconds. One console for everything you run.
              </p>
            </div>

            <div className="flex flex-wrap gap-2.5">
              {FEATURES.map((f) => (
                <span
                  key={f.label}
                  className="inline-flex items-center gap-2 rounded-full border border-border bg-card/60 px-3 py-1.5 text-xs font-medium text-muted-foreground backdrop-blur"
                >
                  <f.icon size={14} className="text-primary" />
                  {f.label}
                </span>
              ))}
            </div>

            <div className="flex flex-col gap-2 text-xs text-muted-foreground/80 sm:flex-row sm:gap-6">
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck size={14} className="text-success" />
                httpOnly cookie sessions
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Zap size={14} className="text-warning" />
                Auto-generated subdomains
              </span>
            </div>
          </div>

          {/* Right: sign-in card */}
          <div className="animate-in-up [animation-delay:80ms]">
            <div className="card-surface glass shadow-card p-8">
              <div className="mb-6 space-y-1">
                <h2 className="text-xl font-semibold">Welcome back</h2>
                <p className="text-sm text-muted-foreground">
                  Sign in to manage your cloud resources.
                </p>
              </div>

              {(err || login.isError) && (
                <div className="mb-4 rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
                  {err ||
                    (login.error instanceof Error
                      ? login.error.message
                      : "Login failed.")}
                </div>
              )}

              <div className="flex flex-col items-center gap-3">
                {/* Google Identity Services renders its own branded button inside
                    an iframe. GIS wraps it in nested flex containers that default
                    to left-align; we center the button block with auto margins so
                    it sits in the middle of the card regardless of card width. */}
                <div className="gsi-button-wrap flex w-full justify-center [&_iframe]:!hidden [&>div>div>div]:mx-auto">
                  <GoogleLogin
                    onSuccess={(cred) => {
                      if (!cred.credential) {
                        setErr("No credential returned by Google.");
                        return;
                      }
                      setErr(null);
                      login.mutate(cred.credential, {
                        onSuccess: () => navigate(from, { replace: true }),
                        onError: (e) =>
                          setErr(
                            e instanceof Error ? e.message : "Login failed."
                          ),
                      });
                    }}
                    onError={() => setErr("Google sign-in failed.")}
                    text="continue_with"
                    shape="rectangular"
                    size="large"
                    width="320"
                  />
                </div>

                <div className="flex w-full items-center gap-3 py-1 text-xs text-muted-foreground/70">
                  <span className="h-px flex-1 bg-border" />
                  or
                  <span className="h-px flex-1 bg-border" />
                </div>

                <p className="text-center text-xs text-muted-foreground/80">
                  Use your Google account to sign in securely.
                </p>
              </div>

              <p className="mt-6 text-center text-xs text-muted-foreground/80">
                By continuing you agree to use CampusCloud Pro for development and
                personal deployments.
              </p>
            </div>

            <p className="mt-4 text-center text-xs text-muted-foreground/70">
              Your session is stored in an httpOnly cookie — nothing sensitive
              lives in the browser.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
