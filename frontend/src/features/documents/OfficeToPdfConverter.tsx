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

interface OfficeToPdfConverterProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

function failureMessage(code: string | null | undefined): string {
  if (code === "password_protected") {
    return "El archivo tiene contraseña. Quítasela y vuelve a subirlo.";
  }
  if (code === "conversion_timeout") {
    return "El archivo es demasiado grande para convertirlo a PDF.";
  }
  if (code === "invalid_file") {
    return "El archivo no es un Word o Excel válido.";
  }
  return code ? `La conversion fallo (${code}).` : "La conversion no se pudo completar.";
}

export default function OfficeToPdfConverter({
  pollIntervalMs,
  maxPollAttempts,
}: OfficeToPdfConverterProps) {
  const [file, setFile] = useState<File | null>(null);
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!file || job.busy) return;
    const formData = new FormData();
    formData.append("file", file);
    void job.submit("/api/v1/documents/convert", formData);
  };

  return (
    <section className="tool-card" aria-label="Word y Excel a PDF">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--pdf">
          <FileTextIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Word y Excel a PDF</h2>
          <p>En Excel, cada hoja se ajusta para que no se corten las columnas.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="office-file"
            label="Archivo de Word o Excel"
            hint="DOCX, DOC, XLSX o XLS · hasta 50 MB"
            accept=".docx,.doc,.xlsx,.xls,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/msword,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/vnd.ms-excel"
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
          Convertir a PDF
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
