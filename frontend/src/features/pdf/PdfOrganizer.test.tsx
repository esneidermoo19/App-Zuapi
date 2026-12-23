import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import PdfOrganizer from "./PdfOrganizer";
import { openPdf, PdfPasswordError } from "./pdfThumbnails";

vi.mock("./pdfThumbnails", async (original) => ({
  ...(await original<typeof import("./pdfThumbnails")>()),
  openPdf: vi.fn(),
}));

/** jsdom no implementa PointerEvent. */
class FakePointerEvent extends MouseEvent {
  readonly pointerId: number;
  readonly pointerType: string;

  constructor(type: string, init: PointerEventInit = {}) {
    super(type, init);
    this.pointerId = init.pointerId ?? 1;
    this.pointerType = init.pointerType ?? "mouse";
  }
}

beforeEach(() => {
  vi.stubGlobal("PointerEvent", FakePointerEvent);
  vi.mocked(openPdf).mockResolvedValue({
    pageCount: 3,
    renderPage: async (number) => `data:image/jpeg;base64,${number}`,
    close: vi.fn(),
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  Reflect.deleteProperty(document, "elementFromPoint");
});

function chooseFile() {
  fireEvent.change(screen.getByLabelText("PDF para organizar"), {
    target: { files: [new File(["datos"], "informe.pdf")] },
  });
}

async function openOrganizer() {
  render(<PdfOrganizer pollIntervalMs={10} />);
  chooseFile();
  await screen.findByRole("img", { name: "Página 3" });
}

function cards(): HTMLElement[] {
  return within(screen.getByRole("list", { name: "Páginas" })).getAllByRole("listitem");
}

const order = () => cards().map((card) => Number(card.dataset.page));
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const rotation = (number: number) =>
  screen.getByRole("img", { name: `Página ${number}` }).style.transform;

function mockServer() {
  const fn = vi.fn(async (url: RequestInfo | URL, _init?: RequestInit) => {
    const status = String(url).endsWith("/organize") ? "queued" : "done";
    return { ok: true, status: 200, json: async () => ({ job_id: "abc", status }) };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

test("muestra una miniatura por pagina y Guardar deshabilitado sin cambios", async () => {
  await openOrganizer();
  expect(order()).toEqual([1, 2, 3]);
  expect(screen.getAllByRole("img")).toHaveLength(3);
  expect(screen.getByRole("button", { name: "Guardar PDF" })).toBeDisabled();
});

test("mover una pagina con los botones", async () => {
  await openOrganizer();
  click("Mover página 3 hacia atrás");
  click("Mover página 3 hacia atrás");
  expect(order()).toEqual([3, 1, 2]);
  expect(screen.getByRole("button", { name: "Mover página 3 hacia atrás" })).toBeDisabled();
});

test("mover una pagina arrastrando cuenta como un solo cambio", async () => {
  await openOrganizer();
  const [first, second, third] = cards();
  const under = vi.fn<() => Element>();
  Object.assign(document, { elementFromPoint: under });

  fireEvent.pointerDown(first, { button: 0, pointerType: "mouse" });
  under.mockReturnValue(second);
  fireEvent.pointerMove(window);
  under.mockReturnValue(third);
  fireEvent.pointerMove(window);
  fireEvent.pointerUp(window);
  expect(order()).toEqual([2, 3, 1]);

  under.mockReturnValue(cards()[0]);
  fireEvent.pointerMove(window);
  expect(order()).toEqual([2, 3, 1]);

  click("Deshacer");
  expect(order()).toEqual([1, 2, 3]);
});

test("girar una pagina", async () => {
  await openOrganizer();
  click("Girar página 2");
  expect(rotation(2)).toBe("rotate(90deg)");
  expect(rotation(1)).toBe("rotate(0deg)");
});

test("girar todas las paginas", async () => {
  await openOrganizer();
  click("Girar todas");
  expect([1, 2, 3].map(rotation)).toEqual(Array(3).fill("rotate(90deg)"));
});

test("cuatro giros dejan la pagina como estaba", async () => {
  await openOrganizer();
  for (let turn = 0; turn < 4; turn += 1) click("Girar página 1");
  expect(screen.getByRole("button", { name: "Guardar PDF" })).toBeDisabled();
});

test("quitar una pagina y deshacer", async () => {
  await openOrganizer();
  click("Quitar página 2");
  expect(order()).toEqual([1, 3]);
  expect(screen.getByText("2 de 3 páginas")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Quitar página 3" })).toHaveFocus();

  click("Deshacer");
  expect(await screen.findByRole("img", { name: "Página 2" })).toBeInTheDocument();
  expect(order()).toEqual([1, 2, 3]);
});

test("no se puede quitar la ultima pagina", async () => {
  await openOrganizer();
  click("Quitar página 1");
  click("Quitar página 2");
  expect(screen.getByRole("button", { name: "Quitar página 3" })).toBeDisabled();
});

test("restablecer vuelve al original", async () => {
  await openOrganizer();
  click("Girar página 1");
  click("Mover página 1 hacia adelante");
  click("Restablecer");
  expect(order()).toEqual([1, 2, 3]);
  expect(rotation(1)).toBe("rotate(0deg)");
});

test("guardar envia el archivo y las paginas, y un cambio posterior oculta la descarga", async () => {
  const fetchMock = mockServer();
  await openOrganizer();
  click("Mover página 3 hacia atrás");
  click("Mover página 3 hacia atrás");
  click("Girar página 1");
  click("Quitar página 2");
  click("Guardar PDF");

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");
  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/pdf/organize");
  const body = init?.body as FormData;
  expect((body.get("file") as File).name).toBe("informe.pdf");
  expect(body.get("pages")).toBe("3,1:90");

  click("Girar página 3");
  expect(screen.queryByRole("link", { name: "Descargar" })).toBeNull();
});

test("archivo que no se puede leer", async () => {
  vi.mocked(openPdf).mockRejectedValue(new Error("Invalid PDF structure."));
  render(<PdfOrganizer />);
  chooseFile();
  expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo leer el PDF");
});

test("PDF con contrasena", async () => {
  vi.mocked(openPdf).mockRejectedValue(new PdfPasswordError());
  render(<PdfOrganizer />);
  chooseFile();
  expect(await screen.findByRole("alert")).toHaveTextContent("contraseña");
});

test("PDF con demasiadas paginas", async () => {
  const reply = { job_id: "abc", status: "failed", error: "file_too_complex" };
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, json: async () => reply })));
  await openOrganizer();
  click("Girar página 1");
  click("Guardar PDF");
  expect(await screen.findByRole("alert")).toHaveTextContent("demasiado grande o complejo");
});

test("sin conexion con el servidor", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  await openOrganizer();
  click("Girar página 1");
  click("Guardar PDF");
  expect(await screen.findByRole("alert")).toHaveTextContent(/servidor/);
});
