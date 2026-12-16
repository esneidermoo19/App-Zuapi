import { useState } from "react";
import Dropzone from "../../components/Dropzone";
import FileList from "../../components/FileList";
import Spinner from "../../components/Spinner";
import StatusBadge from "../../components/StatusBadge";
import {
  AlertCircleIcon,
  CheckIcon,
  DownloadIcon,
  FileTextIcon,
} from "../../components/icons";
import { useConversionJob } from "../../hooks/useConversionJob";

type Mode = "merge" | "split";

interface PdfToolsProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

function failureMessage(code: string | null | undefined): string {
  if (code === "page_out_of_range") {
    return "El rango incluye paginas que no existen.";
  }
  if (code === "invalid_file") {
    return "Alguno de los archivos no es valido.";
  }
  return code ? `La operacion fallo (${code}).` : "La operacion no se pudo completar.";
}

export default function PdfTools({ pollIntervalMs, maxPollAttempts }: PdfToolsProps) {
  const [mode, setMode] = useState<Mode>("merge");
  const [mergeFiles, setMergeFiles] = useState<File[]>([]);
  const [splitFile, setSplitFile] = useState<File | null>(null);
  const [ranges, setRanges] = useState("");
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  const changeMode = (next: Mode) => {
    setMode(next);
    job.reset();
  };

  const updateMergeFiles = (files: File[]) => {
    setMergeFiles(files);
    job.reset();
  };

  const canSubmit =
    !job.busy && (mode === "merge" ? mergeFiles.length >= 2 : splitFile !== null);

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSubmit) return;

    const formData = new FormData();
    if (mode === "merge") {
      mergeFiles.forEach((file) => formData.append("files", file));
      void job.submit("/api/v1/pdf/merge", formData);
    } else if (splitFile) {
      formData.append("file", splitFile);
      if (ranges.trim()) formData.append("ranges", ranges.trim());
      void job.submit("/api/v1/pdf/split", formData);
    }
  };

  const actionLabel = mode === "merge" ? "Unir" : "Dividir";

  return (
    <section className="tool-card" aria-label="Unir y dividir PDF">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--pdf">
          <FileTextIcon />
        </div>
        <div className="tool-card__titles">
          <h2>PDF</h2>
          <p>Une PDF y fotos, o divide un PDF.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <fieldset className="segmented">
          <legend className="visually-hidden">Operacion</legend>
          {(["merge", "split"] as const).map((option) => (
            <label
              key={option}
              className={`segmented__option${mode === option ? " segmented__option--active" : ""}`}
            >
              <input
                className="visually-hidden"
                type="radio"
                name="pdf-mode"
                value={option}
                checked={mode === option}
                onChange={() => changeMode(option)}
              />
              {option === "merge" ? "Unir" : "Dividir"}
            </label>
          ))}
        </fieldset>

        {mode === "merge" ? (
          <div className="field">
            <Dropzone
              id="pdf-merge-files"
              label="Archivos para unir"
              hint="PDF, JPG, PNG o WEBP · hasta 20 archivos y 50 MB en total"
              accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/jpeg,image/png,image/webp"
              multiple
              onFiles={(files) => updateMergeFiles([...mergeFiles, ...files])}
            />
            <FileList
              label="Orden de los archivos"
              files={mergeFiles}
              onChange={updateMergeFiles}
            />
          </div>
        ) : (
          <>
            <div className="field">
              <Dropzone
                id="pdf-split-file"
                label="PDF para dividir"
                hint="PDF · hasta 50 MB"
                accept=".pdf,application/pdf"
                onFile={(file) => {
                  setSplitFile(file);
                  job.reset();
                }}
              />
              {splitFile && (
                <p className="field__file">
                  <CheckIcon />
                  {splitFile.name}
                </p>
              )}
            </div>
            <div className="field">
              <label className="field__label" htmlFor="pdf-ranges">
                Rangos
              </label>
              <input
                id="pdf-ranges"
                className="select text-input"
                type="text"
                placeholder="Vacio = cada pagina · ej. 1-3,4-10"
                value={ranges}
                onChange={(event) => setRanges(event.target.value)}
              />
            </div>
          </>
        )}

        <button className="btn btn--primary" type="submit" disabled={!canSubmit}>
          {job.busy && <Spinner />}
          {actionLabel}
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
