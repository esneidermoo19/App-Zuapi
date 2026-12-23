import { useCallback, useEffect, useRef, useState } from "react";
import { securityFailureMessage } from "./securityMessages";

export type JobStatus = "queued" | "processing" | "done" | "failed";

interface JobResponse {
  job_id: string;
  status: JobStatus;
  error?: string | null;
  result_size?: number | null;
}

interface ErrorResponse {
  detail?: {
    message?: string;
  };
}

export interface ConversionJobOptions {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
  /** Traduce el codigo de error de un job fallido a un mensaje para el usuario. */
  failureMessage: (code: string | null | undefined) => string;
}

function serverMessage(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("detail" in body)) {
    return undefined;
  }
  const detail = (body as ErrorResponse).detail;
  return typeof detail?.message === "string" ? detail.message : undefined;
}

/**
 * Envia un formulario a un endpoint que crea un job, consulta su estado
 * hasta que termina y expone el resultado. Compartido por los modulos nuevos.
 */
export function useConversionJob({
  pollIntervalMs = 1000,
  maxPollAttempts = 120,
  failureMessage,
}: ConversionJobOptions) {
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [resultSize, setResultSize] = useState<number | null>(null);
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

  const pollJob = async (id: string, requestId: number, attempt: number): Promise<void> => {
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
        setResultSize(job.result_size ?? null);
        setBusy(false);
        return;
      }
      if (job.status === "failed") {
        setError(securityFailureMessage(job.error) ?? failureMessage(job.error));
        setBusy(false);
        return;
      }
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
    } catch {
      if (requestId === requestIdRef.current) {
        setError("No se pudo conectar con el servidor.");
        setBusy(false);
      }
    }
  };

  const reset = useCallback(() => {
    requestIdRef.current += 1;
    clearPollingTimer();
    setBusy(false);
    setStatus(null);
    setJobId(null);
    setResultSize(null);
    setError(null);
  }, []);

  const submit = async (url: string, formData: FormData): Promise<void> => {
    const requestId = ++requestIdRef.current;
    clearPollingTimer();
    setBusy(true);
    setStatus("queued");
    setJobId(null);
    setResultSize(null);
    setError(null);

    try {
      const response = await fetch(url, { method: "POST", body: formData });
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

  return { busy, status, jobId, resultSize, error, submit, reset };
}
