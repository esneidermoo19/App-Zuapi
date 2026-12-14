import AudioConverter from "./features/audio/AudioConverter";
import DocumentConverter from "./features/documents/DocumentConverter";
import ImageBackgroundRemover from "./features/images/ImageBackgroundRemover";

export default function App() {
  return (
    <main>
      <h1>Conversor de archivos</h1>
      <p>Audio, documentos e imagenes.</p>
      <AudioConverter />
      <DocumentConverter />
      <ImageBackgroundRemover />
    </main>
  );
}
