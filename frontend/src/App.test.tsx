import { fireEvent, render, screen } from "@testing-library/react";
import App from "./App";

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

test("muestra el titulo principal", () => {
  render(<App />);
  expect(
    screen.getByRole("heading", { name: /conversor de archivos/i }),
  ).toBeInTheDocument();
});

test("muestra el selector con todas las herramientas", () => {
  render(<App />);
  const names = screen
    .getAllByRole("tab")
    .map((tab) => tab.querySelector(".picker__name")?.textContent);
  expect(names).toEqual([
    "Convertir audio",
    "PDF a Word",
    "Word y Excel a PDF",
    "Quitar fondo",
    "Unir o dividir PDF",
    "Organizar páginas",
    "Comprimir PDF",
    "Proteger PDF",
    "Fotos a PDF o Word",
    "Pasar a Markdown",
  ]);
});

test("sin enlace, esta seleccionada Convertir audio y solo se ve su panel", () => {
  render(<App />);
  expect(screen.getByRole("tab", { name: /convertir audio/i })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  expect(screen.getAllByRole("tabpanel")).toHaveLength(1);
  expect(screen.getByRole("region", { name: "Conversor de audio" })).toBeVisible();
  expect(screen.queryByRole("region", { name: "Unir y dividir PDF" })).toBeNull();
});

test("cambiar de herramienta muestra su panel, oculta el anterior y cambia la direccion", () => {
  render(<App />);
  fireEvent.click(screen.getByRole("tab", { name: /unir o dividir pdf/i }));

  expect(screen.getByRole("region", { name: "Unir y dividir PDF" })).toBeVisible();
  expect(screen.queryByRole("region", { name: "Conversor de audio" })).toBeNull();
  expect(window.location.hash).toBe("#pdf");
});

test("abrir con #markdown selecciona Pasar a Markdown", () => {
  window.history.replaceState(null, "", "/#markdown");
  render(<App />);
  expect(screen.getByRole("tab", { name: /pasar a markdown/i })).toHaveAttribute(
    "aria-selected",
    "true",
  );
});

test("volver a una herramienta conserva el archivo elegido", () => {
  render(<App />);
  const file = new File(["a"], "cancion.wav", { type: "audio/wav" });
  fireEvent.change(screen.getByLabelText("Archivo de audio"), {
    target: { files: [file] },
  });

  fireEvent.click(screen.getByRole("tab", { name: /quitar fondo/i }));
  fireEvent.click(screen.getByRole("tab", { name: /convertir audio/i }));

  expect(screen.getByText("cancion.wav")).toBeInTheDocument();
});

test("la flecha hacia abajo pasa a la siguiente herramienta y le da el foco", () => {
  render(<App />);
  const audio = screen.getByRole("tab", { name: /convertir audio/i });
  audio.focus();
  fireEvent.keyDown(audio, { key: "ArrowDown" });

  const next = screen.getByRole("tab", { name: /pdf a word/i });
  expect(next).toHaveAttribute("aria-selected", "true");
  expect(next).toHaveFocus();
});

function makeCarousel(scrollWidth: number, clientWidth: number) {
  const picker = screen.getByRole("tablist", { name: "Herramientas" });
  Object.defineProperty(picker, "scrollWidth", { configurable: true, value: scrollWidth });
  Object.defineProperty(picker, "clientWidth", { configurable: true, value: clientWidth });
  const scrollTo = vi.fn();
  picker.scrollTo = scrollTo as unknown as typeof picker.scrollTo;
  return { picker, scrollTo };
}

test("en el celular, la herramienta elegida se desliza hasta quedar de primera", () => {
  render(<App />);
  const { picker, scrollTo } = makeCarousel(1600, 390);
  picker.getBoundingClientRect = () => ({ left: 0 }) as DOMRect;
  const tab = screen.getByRole("tab", { name: /comprimir pdf/i });
  tab.getBoundingClientRect = () => ({ left: 900 }) as DOMRect;

  fireEvent.click(tab);

  expect(scrollTo).toHaveBeenCalledWith({ left: 900, behavior: "smooth" });
});

test("en escritorio la lista no se desplaza al elegir otra herramienta", () => {
  render(<App />);
  const { scrollTo } = makeCarousel(300, 300);
  fireEvent.click(screen.getByRole("tab", { name: /comprimir pdf/i }));
  expect(scrollTo).not.toHaveBeenCalled();
});
