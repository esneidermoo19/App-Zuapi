import { useState } from "react";
import Dropzone from "../../components/Dropzone";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import {
  AlertCircleIcon,
  CheckIcon,
  DownloadIcon,
  FileTextIcon,
} from "../../components/icons";
import { useConversionJob } from "../../hooks/useConversionJob";

interface MarkdownConverterProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

function failureMessage(code: string | null | undefined): string {
  if (code === "no_text_found") {
    return "El PDF no tiene texto (puede ser un escaneo).";
  }
  if (code === "invalid_file") {
    return "El archivo no es valido.";
  }
  return code ? `La conversion fallo (${code}).` : "La conversion no se pudo completar.";
}

export default function MarkdownConverter({
  pollIntervalMs,
  maxPollAttempts,
}: MarkdownConverterProps) {
  const [file, setFile] = useState<File | null>(null);
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file || job.busy) return;
    const formData = new FormData();
    formData.append("file", file);
    void job.submit("/api/v1/markdown/convert", formData);
  };

  return (
    <section className="tool-card" aria-label="Conversor a Markdown">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--markdown">
          <FileTextIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Markdown</h2>
          <p>Excel, PDF o Word a Markdown.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="markdown-file"
            label="Archivo (Excel, PDF o Word)"
            hint="XLSX, PDF o DOCX · hasta 50 MB"
            accept=".xlsx,.pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            onFile={(chosen) => {
              setFile(chosen);
              job.reset();
            }}
          />
          {file && (
            <p className="field__file">
              <CheckIcon />
              {file.name}
            </p>
          )}
        </div>

        <button className="btn btn--primary" type="submit" disabled={!file || job.busy}>
          {job.busy && <Spinner />}
          Convertir a Markdown
        </button>
      </form>

      <div className="tool-card__footer">
        {job.busy && job.status && (
          <div className="status-row" role="status">
            <Spinner />
            <StatusBadge status={job.status} />
          </div>
        )}
        {job.error && (
          <p className="alert" role="alert">
            <AlertCircleIcon />
            <span>{job.error}</span>
          </p>
        )}
        {job.status === "done" && job.jobId && (
          <a className="btn btn--download" href={`/api/v1/jobs/${job.jobId}/download`}>
            <DownloadIcon />
            Descargar
          </a>
        )}
      </div>
    </section>
  );
}
