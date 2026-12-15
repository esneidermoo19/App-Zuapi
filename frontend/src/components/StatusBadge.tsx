type JobStatus = "queued" | "processing" | "done" | "failed";

const LABELS: Record<JobStatus, string> = {
  queued: "En cola",
  processing: "Procesando",
  done: "Listo",
  failed: "Error",
};

export default function StatusBadge({ status }: { status: JobStatus }) {
  return (
    <span className={`status-badge status-badge--${status}`}>
      <span className="status-badge__dot" aria-hidden="true" />
      {LABELS[status]}
    </span>
  );
}
