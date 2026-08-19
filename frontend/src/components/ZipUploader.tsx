import { useState } from "react";
import { api } from "../lib/api";
import { Button, Field, Input } from "./ui";
import { UploadCloud, FileArchive, Loader2 } from "lucide-react";

export default function ZipUploader({
  projectId,
  onSuccess,
  onError,
}: {
  projectId: string;
  onSuccess: (resourceId: string) => void;
  onError: (msg: string) => void;
}) {
  const [name, setName] = useState("");
  const [spaMode, setSpaMode] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);

  return (
    <div className="flex flex-col gap-4">
      <Field label="Name">
        <Input
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
      </Field>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={spaMode}
          onChange={(e) => setSpaMode(e.target.checked)}
          className="h-4 w-4 rounded border-border accent-[hsl(var(--primary))]"
        />
        SPA mode (fall back to index.html for client-side routing)
      </label>

      <Field label="Zip file" hint="Must contain index.html at the root (or in a single top-level folder). Max 200MB.">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer.files?.[0];
            if (f) {
              setFile(f);
              setProgress(0);
            }
          }}
          className={`flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-4 py-8 text-center transition-colors ${
            dragging
              ? "border-primary bg-primary/10"
              : "border-border bg-muted/30 hover:border-primary/40 hover:bg-muted/50"
          }`}
        >
          {file ? (
            <>
              <FileArchive size={28} className="text-primary" />
              <p className="text-sm font-medium">{file.name}</p>
              <p className="text-xs text-muted-foreground">
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </p>
            </>
          ) : (
            <>
              <UploadCloud size={28} className="text-muted-foreground" />
              <p className="text-sm font-medium">
                Drag & drop a zip here, or click to browse
              </p>
              <p className="text-xs text-muted-foreground">.zip files only</p>
            </>
          )}
          <input
            type="file"
            accept=".zip"
            required
            onChange={(e) => {
              setFile(e.target.files?.[0] || null);
              setProgress(0);
            }}
            className="hidden"
          />
        </div>
        <button
          onClick={() => {
            const input = document.createElement("input");
            input.type = "file";
            input.accept = ".zip";
            input.onchange = (e) => {
              const f = (e.target as HTMLInputElement).files?.[0];
              if (f) {
                setFile(f);
                setProgress(0);
              }
            };
            input.click();
          }}
          className="mt-2 self-start text-xs text-primary hover:underline"
        >
          Browse files
        </button>
      </Field>

      {busy && progress > 0 && (
        <div className="flex flex-col gap-1.5">
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
            <div
              className="h-full brand-gradient transition-all"
              style={{ width: `${progress}%` }}
            />
          </div>
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Loader2 size={12} className="animate-spin" />
            {progress < 100 ? `Uploading… ${progress}%` : "Building & deploying image…"}
          </p>
        </div>
      )}

      <Button
        onClick={async () => {
          if (!file || !name) return;
          setBusy(true);
          setProgress(0);
          onError("");
          try {
            const r = await api.staticSites.createZip(
              projectId,
              { name, spa_mode: spaMode },
              file,
              setProgress
            );
            onSuccess(r.id);
          } catch (err) {
            onError(err instanceof Error ? err.message : "Upload failed");
          } finally {
            setBusy(false);
          }
        }}
        disabled={busy || !file || !name}
        className="self-start"
      >
        {busy ? "Working…" : "Upload & deploy"}
      </Button>
    </div>
  );
}
