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

type Level = "low" | "medium" | "high";

const LEVELS: { value: Level; name: string; hint: string }[] = [
  {
    value: "low",
    name: "Mejor calidad",
    hint: "Las imágenes casi no cambian. Buena opción si vas a imprimir.",
  },
  {
    value: "medium",
    name: "Recomendada",
    hint: "Baja bastante el peso y se ve bien en pantalla.",
  },
  {
    value: "high",
    name: "Menor peso",
    hint: "El archivo más liviano. Las fotos pierden detalle.",
  },
];

const MB = 1024 * 1024;
const EMAIL_LIMIT_BYTES = 25 * MB;

interface PdfCompressorProps {
  pollIntervalMs?: number;
  maxPollAttempts?: number;
}

function failureMessage(code: string | null | undefined): string {
  if (code === "password_protected") {
    return "Este PDF tiene contraseña. Quítasela y vuelve a intentarlo.";
  }
  if (code === "invalid_file") {
    return "El archivo no es un PDF válido.";
  }
  if (code === "timeout") {
    return "El PDF tardó demasiado en comprimirse. Prueba a dividirlo antes.";
  }
  return code ? `La compresión falló (${code}).` : "La compresión no se pudo completar.";
}

function formatSize(bytes: number): string {
  const [value, unit] = bytes >= MB ? [bytes / MB, "MB"] : [Math.max(bytes / 1024, 0.1), "KB"];
  return `${value.toLocaleString("es", { maximumFractionDigits: 1 })} ${unit}`;
}

function resultMessage(before: number, after: number): string {
  if (after >= before) {
    return "Este PDF ya estaba optimizado: no se pudo reducir más.";
  }
  const saved = Math.floor((1 - after / before) * 100);
  const detail = saved >= 1 ? ` (${saved} % menos)` : "";
  return `De ${formatSize(before)} a ${formatSize(after)}${detail}`;
}

export default function PdfCompressor({
  pollIntervalMs,
  // El servidor corta la compresion a los 300 s.
  maxPollAttempts = 310,
}: PdfCompressorProps) {
  const [file, setFile] = useState<File | null>(null);
  const [level, setLevel] = useState<Level>("medium");
  const job = useConversionJob({ pollIntervalMs, maxPollAttempts, failureMessage });

  const canSubmit = !job.busy && file !== null;

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canSubmit) return;
    const formData = new FormData();
    formData.append("file", file);
    formData.append("level", level);
    void job.submit("/api/v1/pdf/compress", formData);
  };

  return (
    <section className="tool-card" aria-label="Comprimir PDF">
      <div className="tool-card__header">
        <div className="tool-card__icon tool-card__icon--pdf">
          <FileTextIcon />
        </div>
        <div className="tool-card__titles">
          <h2>Comprimir PDF</h2>
          <p>Reduce el peso de un PDF para enviarlo por correo.</p>
        </div>
      </div>

      <form className="tool-form" onSubmit={handleSubmit}>
        <div className="field">
          <Dropzone
            id="pdf-compress-file"
            label="PDF para comprimir"
            hint="PDF · hasta 50 MB"
            accept=".pdf,application/pdf"
            onFile={(next) => {
              setFile(next);
              job.reset();
            }}
          />
          {file && (
            <p className="field__file">
              <CheckIcon />
              {file.name} · {formatSize(file.size)}
            </p>
          )}
        </div>

        <div className="field">
          <fieldset className="segmented segmented--three" aria-describedby="pdf-compress-hint">
            <legend className="visually-hidden">Nivel de compresión</legend>
            {LEVELS.map((option) => (
              <label
                key={option.value}
                className={`segmented__option${level === option.value ? " segmented__option--active" : ""}`}
              >
                <input
                  className="visually-hidden"
                  type="radio"
                  name="pdf-compress-level"
                  value={option.value}
                  checked={level === option.value}
                  onChange={() => {
                    setLevel(option.value);
                    job.reset();
                  }}
                />
                {option.name}
              </label>
            ))}
          </fieldset>
          <p id="pdf-compress-hint" className="field__note">
            {LEVELS.find((option) => option.value === level)?.hint}
          </p>
        </div>

        <button className="btn btn--primary" type="submit" disabled={!canSubmit}>
          {job.busy && <Spinner />}
          Comprimir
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
          <>
            {file && job.resultSize !== null && (
              <div className="size-result" role="status">
                <p className="size-result__main">{resultMessage(file.size, job.resultSize)}</p>
                {job.resultSize > EMAIL_LIMIT_BYTES && (
                  <p>
                    Todavía pesa más de 25 MB, el máximo de muchos correos.
                    {level !== "high" && " Prueba con «Menor peso»."}
                  </p>
                )}
              </div>
            )}
            <a className="btn btn--download" href={`/api/v1/jobs/${job.jobId}/download`}>
              <DownloadIcon />
              Descargar
            </a>
          </>
        )}
      </div>
    </section>
  );
}
