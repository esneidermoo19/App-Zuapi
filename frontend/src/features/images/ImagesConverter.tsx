import { useState } from "react";
import Dropzone from "../../components/Dropzone";
import FileList from "../../components/FileList";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import { AlertCircleIcon, DownloadIcon, FileTextIcon } from "../../components/icons";
import { useConversionJob } from "../../hooks/useConversionJob";

type Target = "pdf" | "docx";

const ENDPOINTS: Record<Target, string> = {
  pdf: "/api/v1/images/to-pdf",
  docx: "/api/v1/images/to-docx",
};

interface ImagesConverterProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

function failureMessage(code: string | null | undefined): string {
  if (code === "no_text_found") {
    return "No se encontro texto en las fotos.";
  }
  if (code === "invalid_file") {
    return "Alguna de las fotos no es valida.";
  }
  return code ? `La conversion fallo (${code}).` : "La conversion no se pudo completar.";
}

export default function ImagesConverter({ pollIntervalMs, maxPollAttempts }: ImagesConverterProps) {
  const [files, setFiles] = useState<File[]>([]);
  const [target, setTarget] = useState<Target>("pdf");
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  const updateFiles = (next: File[]) => {
    setFiles(next);
    job.reset();
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (files.length === 0 || job.busy) return;
    const formData = new FormData();
    files.forEach((file) => formData.append("files", file));
    void job.submit(ENDPOINTS[target], formData);
  };

  return (
    <section className="tool-card" aria-label="Fotos a PDF o Word">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--photos">
          <FileTextIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Fotos a PDF o Word</h2>
          <p>Junta fotos en un PDF o saca su texto a Word.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="images-convert-files"
            label="Fotos"
            hint="JPG, PNG o WEBP · hasta 20 fotos y 50 MB en total"
            accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
            multiple
            onFiles={(added) => updateFiles([...files, ...added])}
          />
          <FileList label="Orden de las fotos" files={files} onChange={updateFiles} />
        </div>

        <div className="field">
          <label className="field__label" htmlFor="images-convert-target">
            Formato de salida
          </label>
          <select
            className="select"
            id="images-convert-target"
            value={target}
            onChange={(event) => {
              setTarget(event.target.value as Target);
              job.reset();
            }}
          >
            <option value="pdf">PDF</option>
            <option value="docx">Word (texto editable)</option>
          </select>
          {target === "docx" && (
            <p className="field__note">Funciona mejor con fotos nitidas de texto impreso.</p>
          )}
        </div>

        <button
          className="btn btn--primary"
          type="submit"
          disabled={files.length === 0 || job.busy}
        >
          {job.busy && <Spinner />}
          Convertir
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
