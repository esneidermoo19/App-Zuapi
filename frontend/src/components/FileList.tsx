import { CheckIcon } from "./icons";

interface FileListProps {
  files: File[];
  onChange: (files: File[]) => void;
  label: string;
}

function move<T>(items: T[], from: number, to: number): T[] {
  const next = [...items];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}

/** Lista ordenable de archivos: subir, bajar y quitar. El orden es el de envio. */
export default function FileList({ files, onChange, label }: FileListProps) {
  if (files.length === 0) return null;

  return (
    <ol className="file-list" aria-label={label}>
      {files.map((file, index) => (
        <li className="file-list__item" key={`${file.name}-${index}`}>
          <CheckIcon />
          <span className="file-list__name">{file.name}</span>
          <button
            type="button"
            className="file-list__btn"
            aria-label={`Subir ${file.name}`}
            disabled={index === 0}
            onClick={() => onChange(move(files, index, index - 1))}
          >
            ↑
          </button>
          <button
            type="button"
            className="file-list__btn"
            aria-label={`Bajar ${file.name}`}
            disabled={index === files.length - 1}
            onClick={() => onChange(move(files, index, index + 1))}
          >
            ↓
          </button>
          <button
            type="button"
            className="file-list__btn"
            aria-label={`Quitar ${file.name}`}
            onClick={() => onChange(files.filter((_, position) => position !== index))}
          >
            ×
          </button>
        </li>
      ))}
    </ol>
  );
}
