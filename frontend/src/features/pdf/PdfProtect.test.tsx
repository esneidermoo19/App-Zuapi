import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import PdfProtect from "./PdfProtect";

function mockJob(final: { status: string; error?: string } = { status: "done" }) {
  const fn = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
    const polling = String(url).includes("/jobs/");
    return {
      ok: true,
      status: polling ? 200 : 202,
      json: async () => ({ job_id: "abc", ...(polling ? final : { status: "queued" }) }),
    };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function sent(fetchMock: ReturnType<typeof mockJob>) {
  const [url, init] = fetchMock.mock.calls[0];
  return { url: String(url), body: init?.body as FormData };
}

function chooseFile() {
  fireEvent.change(screen.getByLabelText("Archivo PDF"), {
    target: { files: [new File(["datos"], "contrato.pdf")] },
  });
}

const choose = (name: string) => fireEvent.click(screen.getByRole("radio", { name }));
const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

afterEach(() => {
  vi.unstubAllGlobals();
});

test("muestra las tres opciones", () => {
  render(<PdfProtect />);
  expect(screen.getByRole("radio", { name: "Poner contraseña" })).toBeChecked();
  expect(screen.getByRole("radio", { name: "Quitar contraseña" })).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: "Marca de agua" })).toBeInTheDocument();
});

test("poner contraseña: envia el archivo y la contraseña, y permite descargar", async () => {
  const fetchMock = mockJob();
  render(<PdfProtect pollIntervalMs={10} />);
  chooseFile();
  expect(screen.getByRole("button", { name: "Poner contraseña" })).toBeDisabled();
  type("Contraseña nueva", " clave ñ ");
  press("Poner contraseña");

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");
  const { url, body } = sent(fetchMock);
  expect(url).toBe("/api/v1/pdf/protect");
  expect((body.get("file") as File).name).toBe("contrato.pdf");
  expect(body.get("password")).toBe(" clave ñ ");
});

test("mostrar y ocultar la contraseña", () => {
  render(<PdfProtect />);
  const input = screen.getByLabelText("Contraseña nueva");
  expect(input).toHaveAttribute("type", "password");
  press("Mostrar");
  expect(input).toHaveAttribute("type", "text");
  press("Ocultar");
  expect(input).toHaveAttribute("type", "password");
});

test("quitar contraseña: envia la contraseña actual", async () => {
  const fetchMock = mockJob();
  render(<PdfProtect pollIntervalMs={10} />);
  choose("Quitar contraseña");
  chooseFile();
  type("Contraseña actual", "secreta");
  press("Quitar contraseña");
  await screen.findByRole("link", { name: "Descargar" });

  const { url, body } = sent(fetchMock);
  expect(url).toBe("/api/v1/pdf/unlock");
  expect(body.get("password")).toBe("secreta");
});

test("cambiar de opcion conserva el archivo y borra la contraseña", () => {
  render(<PdfProtect />);
  chooseFile();
  type("Contraseña nueva", "secreta");
  choose("Quitar contraseña");
  expect(screen.getByText("contrato.pdf")).toBeInTheDocument();
  expect(screen.getByLabelText("Contraseña actual")).toHaveValue("");
});

test("marca de agua por defecto: icono en el centro", async () => {
  const fetchMock = mockJob();
  render(<PdfProtect pollIntervalMs={10} />);
  choose("Marca de agua");
  chooseFile();
  press("Agregar marca");
  await screen.findByRole("link", { name: "Descargar" });

  const { url, body } = sent(fetchMock);
  expect(url).toBe("/api/v1/pdf/watermark");
  expect(body.get("icon")).toBe("true");
  expect(body.get("layout")).toBe("center");
  expect(body.has("text")).toBe(false);
});

test("marca con texto y posicion: se ve en la vista previa y se envia", async () => {
  const fetchMock = mockJob();
  render(<PdfProtect pollIntervalMs={10} />);
  choose("Marca de agua");
  chooseFile();
  type("Texto (opcional)", "Confidencial");
  choose("Repetida");
  expect(
    screen.getByRole("img", { name: "Vista previa de la marca de agua" }),
  ).toHaveTextContent("Confidencial");
  press("Agregar marca");
  await screen.findByRole("link", { name: "Descargar" });

  const { body } = sent(fetchMock);
  expect(body.get("text")).toBe("Confidencial");
  expect(body.get("layout")).toBe("tile");
});

test("marca vacia: boton deshabilitado", () => {
  render(<PdfProtect />);
  choose("Marca de agua");
  chooseFile();
  fireEvent.click(screen.getByLabelText("Icono de Zuapi"));
  expect(screen.getByRole("button", { name: "Agregar marca" })).toBeDisabled();
  type("Texto (opcional)", "Borrador");
  expect(screen.getByRole("button", { name: "Agregar marca" })).toBeEnabled();
});

test.each([
  ["wrong_password", "La contraseña no es correcta"],
  ["not_protected", "Este PDF no tiene contraseña"],
  ["pdf_protected", "Este PDF ya está protegido"],
  ["invalid_file", "El archivo no es un PDF válido"],
])("error %s: muestra un mensaje claro", async (error, message) => {
  mockJob({ status: "failed", error });
  render(<PdfProtect pollIntervalMs={10} />);
  chooseFile();
  type("Contraseña nueva", "x");
  press("Poner contraseña");
  expect(await screen.findByRole("alert")).toHaveTextContent(message);
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});
