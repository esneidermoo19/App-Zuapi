import { useEffect, useRef, useState } from "react";
import Dropzone from "../../components/Dropzone";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import {
  AlertCircleIcon,
  CheckIcon,
  DownloadIcon,
  WandSparklesIcon,
} from "../../components/icons";
import { securityFailureMessage } from "../../hooks/securityMessages";

type JobStatus = "queued" | "processing" | "done" | "failed";

interface JobResponse {
  job_id: string;
  status: JobStatus;
  error?: string | null;
}

interface ErrorResponse {
  detail?: {
    message?: string;
  };
}

interface ImageBackgroundRemoverProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

function serverMessage(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("detail" in body)) {
    return undefined;
  }

  const detail = (body as ErrorResponse).detail;
  return typeof detail?.message === "string" ? detail.message : undefined;
}

function jobFailureMessage(code: string | null | undefined): string {
  const security = securityFailureMessage(code);
  if (security) return security;
  if (code === "invalid_file") {
    return "La imagen no es valida.";
  }
  return code ? `La conversion fallo (${code}).` : "La conversion no se pudo completar.";
}

function imageFileFromClipboard(data: DataTransfer | null): File | null {
  if (!data) return null;

  const items = Array.from(data.items ?? []);
  const item = items.find(
    (entry) => entry.kind === "file" && entry.type.startsWith("image/"),
  );
  if (item) {
    const file = item.getAsFile();
    if (file) return file;
  }

  return (
    Array.from(data.files ?? []).find((entry) =>
      entry.type.startsWith("image/"),
    ) ?? null
  );
}

export default function ImageBackgroundRemover({
  pollIntervalMs = 1000,
  maxPollAttempts = 120,
}: ImageBackgroundRemoverProps) {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const requestIdRef = useRef(0);
  const previewUrlRef = useRef<string | null>(null);

  const clearPollingTimer = () => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  };

  const clearPreview = () => {
    if (previewUrlRef.current) {
      URL.revokeObjectURL(previewUrlRef.current);
      previewUrlRef.current = null;
    }
    setPreviewUrl(null);
  };

  const setPreviewFor = (next: File | null) => {
    clearPreview();
    if (next) {
      const url = URL.createObjectURL(next);
      previewUrlRef.current = url;
      setPreviewUrl(url);
    }
  };

  useEffect(
    () => () => {
      requestIdRef.current += 1;
      clearPollingTimer();
      if (previewUrlRef.current) {
        URL.revokeObjectURL(previewUrlRef.current);
        previewUrlRef.current = null;
      }
    },
    [],
  );

  const pollJob = async (
    id: string,
    requestId: number,
    attempt: number,
  ): Promise<void> => {
    try {
      const response = await fetch(`/api/v1/jobs/${id}`);
      const body: unknown = await response.json();
      if (requestId !== requestIdRef.current) return;

      if (!response.ok) {
        setError(serverMessage(body) ?? "No se pudo consultar el estado de la conversion.");
        setBusy(false);
        return;
      }

      const job = body as JobResponse;
      setStatus(job.status);

      if (job.status === "done") {
        setBusy(false);
        return;
      }
      if (job.status === "failed") {
        setError(jobFailureMessage(job.error));
        setBusy(false);
        return;
      }
      if (job.status === "queued" || job.status === "processing") {
        if (attempt >= maxPollAttempts) {
          setError("La conversion esta tardando demasiado. Intentalo de nuevo.");
          setBusy(false);
          return;
        }
        timerRef.current = setTimeout(() => {
          timerRef.current = null;
          if (requestId !== requestIdRef.current) return;
          void pollJob(id, requestId, attempt + 1);
        }, pollIntervalMs);
      }
    } catch {
      if (requestId === requestIdRef.current) {
        setError("No se pudo conectar con el servidor.");
        setBusy(false);
      }
    }
  };

  const handleFileChange = (next: File | null) => {
    requestIdRef.current += 1;
    clearPollingTimer();
    setFile(next);
    setPreviewFor(next);
    setBusy(false);
    setStatus(null);
    setJobId(null);
    setError(null);
  };

  const handlePasteRef = useRef<(event: ClipboardEvent) => void>(() => {});
  handlePasteRef.current = (event: ClipboardEvent) => {
    const pasted = imageFileFromClipboard(event.clipboardData);
    if (pasted) handleFileChange(pasted);
  };

  useEffect(() => {
    const listener = (event: ClipboardEvent) => handlePasteRef.current(event);
    window.addEventListener("paste", listener);
    return () => window.removeEventListener("paste", listener);
  }, []);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file || busy) return;

    const requestId = ++requestIdRef.current;
    clearPollingTimer();
    setBusy(true);
    setStatus("queued");
    setJobId(null);
    setError(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch("/api/v1/images/remove-background", {
        method: "POST",
        body: formData,
      });
      const body: unknown = await response.json();
      if (requestId !== requestIdRef.current) return;

      if (!response.ok) {
        setError(serverMessage(body) ?? "No se pudo iniciar la conversion.");
        setBusy(false);
        setStatus(null);
        return;
      }

      const job = body as JobResponse;
      setJobId(job.job_id);
      setStatus(job.status);
      await pollJob(job.job_id, requestId, 1);
    } catch {
      if (requestId === requestIdRef.current) {
        setError("No se pudo conectar con el servidor.");
        setBusy(false);
        setStatus(null);
      }
    }
  };

  return (
    <section className="tool-card" aria-label="Quitar fondo de imagen">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--images">
          <WandSparklesIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Imágenes</h2>
          <p>Quita el fondo y descarga PNG con transparencia.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="image-file"
            label="Archivo de imagen"
            hint="JPG, PNG o WebP · hasta 50 MB"
            accept="image/png,image/jpeg,image/webp"
            onFile={handleFileChange}
          />
          {file && (
            <p className="field__file">
              <CheckIcon />
              {file.name}
            </p>
          )}
        </div>

        <button className="btn btn--primary" type="submit" disabled={!file || busy}>
          {busy && <Spinner />}
          Quitar fondo
        </button>
      </form>

      {file && previewUrl && status !== "done" && (
        <div className="preview-block">
          <img
            className="preview"
            src={previewUrl}
            alt="Imagen original"
          />
        </div>
      )}

      <div className="tool-card__footer">
        {busy && status && (
          <div className="status-row" role="status">
            <Spinner />
            <StatusBadge status={status} />
          </div>
        )}
        {status === "done" && jobId && (
          <div className="preview-pair">
            {previewUrl && (
              <img className="preview" src={previewUrl} alt="Imagen original" />
            )}
            <img
              className="preview"
              src={`/api/v1/jobs/${jobId}/download`}
              alt="Resultado sin fondo"
            />
          </div>
        )}
        {error && (
          <p className="alert" role="alert">
            <AlertCircleIcon />
            <span>{error}</span>
          </p>
        )}
        {status === "done" && jobId && (
          <a className="btn btn--download" href={`/api/v1/jobs/${jobId}/download`}>
            <DownloadIcon />
            Descargar
          </a>
        )}
      </div>
    </section>
  );
}
