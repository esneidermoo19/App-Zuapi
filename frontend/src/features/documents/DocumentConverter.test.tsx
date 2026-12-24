import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import DocumentConverter from "./DocumentConverter";

type Reply = { status: number; body: unknown };

function mockFetch(handler: (url: string, init?: RequestInit) => Reply) {
  const fn = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    const { status, body } = handler(String(url), init);
    return { ok: status >= 200 && status < 300, status, json: async () => body };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function chooseFile(name = "informe.pdf") {
  const input = screen.getByLabelText("Archivo de documento");
  const file = new File(["datos"], name, { type: "application/pdf" });
  fireEvent.change(input, { target: { files: [file] } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("el boton Convertir esta deshabilitado sin archivo", () => {
  render(<DocumentConverter pollIntervalMs={10} />);
  expect(screen.getByRole("button", { name: "Convertir" })).toBeDisabled();
});

test("conversion exitosa: envia el archivo, consulta el job y muestra Descargar", async () => {
  let polls = 0;
  const fetchMock = mockFetch((url) => {
    if (url.endsWith("/api/v1/documents/convert")) {
      return { status: 202, body: { job_id: "abc", status: "queued" } };
    }
    polls += 1;
    return {
      status: 200,
      body: { job_id: "abc", status: polls < 2 ? "processing" : "done" },
    };
  });

  render(<DocumentConverter pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");

  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/documents/convert");
  expect(init?.method).toBe("POST");
  expect((init?.body as FormData).get("file")).toBeInstanceOf(File);
});

test("muestra el mensaje del servidor cuando rechaza el archivo", async () => {
  mockFetch(() => ({
    status: 413,
    body: {
      detail: { code: "file_too_large", message: "El archivo supera el limite de 50 MB." },
    },
  }));

  render(<DocumentConverter pollIntervalMs={10} />);
  chooseFile("grande.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("El archivo supera el limite de 50 MB.");
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});

test("muestra un mensaje claro cuando el job falla con invalid_file", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/documents/convert")) {
      return { status: 202, body: { job_id: "xyz", status: "queued" } };
    }
    return {
      status: 200,
      body: { job_id: "xyz", status: "failed", error: "invalid_file" },
    };
  });

  render(<DocumentConverter pollIntervalMs={10} />);
  chooseFile("roto.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(/documento no es valido/i);
});

test("avisa que el PDF tiene contrasena cuando el job falla con password_protected", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/documents/convert")) {
      return { status: 202, body: { job_id: "xyz", status: "queued" } };
    }
    return {
      status: 200,
      body: { job_id: "xyz", status: "failed", error: "password_protected" },
    };
  });

  render(<DocumentConverter pollIntervalMs={10} />);
  chooseFile("privado.pdf");
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(/tiene contraseña/i);
});

test("al elegir otro archivo desaparece el resultado anterior", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/documents/convert")) {
      return { status: 202, body: { job_id: "abc", status: "queued" } };
    }
    return { status: 200, body: { job_id: "abc", status: "done" } };
  });

  render(<DocumentConverter pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Convertir" }));
  await screen.findByRole("link", { name: "Descargar" });

  chooseFile("otro.docx");
  await waitFor(() =>
    expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "Convertir" })).toBeEnabled();
});

test("permite arrastrar y soltar un archivo en el area de carga", () => {
  render(<DocumentConverter pollIntervalMs={10} />);

  const zone = screen.getByText("Archivo de documento").closest("label");
  expect(zone).not.toBeNull();

  fireEvent.dragOver(zone!);
  expect(zone!.className).toContain("dropzone--drag");

  fireEvent.dragLeave(zone!);
  expect(zone!.className).not.toContain("dropzone--drag");

  const file = new File(["datos"], "arrastrado.pdf", { type: "application/pdf" });
  fireEvent.drop(zone!, { dataTransfer: { files: [file] } });

  expect(screen.getByText("arrastrado.pdf")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Convertir" })).toBeEnabled();
});
