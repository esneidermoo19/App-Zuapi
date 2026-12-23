import { useEffect, useRef, useState } from "react";
import Dropzone from "../../components/Dropzone";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import {
  AlertCircleIcon,
  CheckIcon,
  DownloadIcon,
  FileTextIcon,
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

interface DocumentConverterProps {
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
    return "El documento no es valido.";
  }
  return code ? `La conversion fallo (${code}).` : "La conversion no se pudo completar.";
}

export default function DocumentConverter({
  pollIntervalMs = 1000,
  maxPollAttempts = 120,
}: DocumentConverterProps) {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const requestIdRef = useRef(0);

  const clearPollingTimer = () => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  };

  useEffect(
    () => () => {
      requestIdRef.current += 1;
      clearPollingTimer();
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

  const handleFileChange = (file: File | null) => {
    requestIdRef.current += 1;
    clearPollingTimer();
    setFile(file);
    setBusy(false);
    setStatus(null);
    setJobId(null);
    setError(null);
  };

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
      const response = await fetch("/api/v1/documents/convert", {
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
    <section className="tool-card" aria-label="Conversor de documentos">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--documents">
          <FileTextIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Documentos</h2>
          <p>PDF a Word y Word a PDF.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="document-file"
            label="Archivo de documento"
            hint="PDF o DOCX · hasta 50 MB"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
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
          Convertir
        </button>
      </form>

      <div className="tool-card__footer">
        {busy && status && (
          <div className="status-row" role="status">
            <Spinner />
            <StatusBadge status={status} />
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
