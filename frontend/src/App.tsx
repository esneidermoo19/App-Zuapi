import AudioConverter from "./features/audio/AudioConverter";
import DocumentConverter from "./features/documents/DocumentConverter";

export default function App() {
  return (
    <main>
      <h1>Conversor de archivos</h1>
      <p>Audio, documentos e imagenes.</p>
      <AudioConverter />
      <DocumentConverter />
    </main>
  );
}
