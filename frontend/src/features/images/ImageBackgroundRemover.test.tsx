import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import ImageBackgroundRemover from "./ImageBackgroundRemover";

type Reply = { status: number; body: unknown };

function mockFetch(handler: (url: string, init?: RequestInit) => Reply) {
  const fn = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    const { status, body } = handler(String(url), init);
    return { ok: status >= 200 && status < 300, status, json: async () => body };
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

function chooseFile(name = "foto.png") {
  const input = screen.getByLabelText("Archivo de imagen");
  const file = new File(["datos"], name, { type: "image/png" });
  fireEvent.change(input, { target: { files: [file] } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

test("el boton Quitar fondo esta deshabilitado sin archivo", () => {
  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  expect(screen.getByRole("button", { name: "Quitar fondo" })).toBeDisabled();
});

test("quitado exitoso: envia el archivo, consulta el job y muestra Descargar", async () => {
  let polls = 0;
  const fetchMock = mockFetch((url) => {
    if (url.endsWith("/api/v1/images/remove-background")) {
      return { status: 202, body: { job_id: "abc", status: "queued" } };
    }
    polls += 1;
    return {
      status: 200,
      body: { job_id: "abc", status: polls < 2 ? "processing" : "done" },
    };
  });

  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Quitar fondo" }));

  const link = await screen.findByRole("link", { name: "Descargar" });
  expect(link).toHaveAttribute("href", "/api/v1/jobs/abc/download");

  const [url, init] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("/api/v1/images/remove-background");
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

  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  chooseFile("grande.png");
  fireEvent.click(screen.getByRole("button", { name: "Quitar fondo" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("El archivo supera el limite de 50 MB.");
  expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument();
});

test("muestra un mensaje claro cuando el job falla con invalid_file", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/images/remove-background")) {
      return { status: 202, body: { job_id: "xyz", status: "queued" } };
    }
    return {
      status: 200,
      body: { job_id: "xyz", status: "failed", error: "invalid_file" },
    };
  });

  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  chooseFile("rota.png");
  fireEvent.click(screen.getByRole("button", { name: "Quitar fondo" }));

  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(/imagen no es valida/i);
});

test("al elegir otra imagen desaparece el resultado anterior", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/images/remove-background")) {
      return { status: 202, body: { job_id: "abc", status: "queued" } };
    }
    return { status: 200, body: { job_id: "abc", status: "done" } };
  });

  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Quitar fondo" }));
  await screen.findByRole("link", { name: "Descargar" });

  chooseFile("otra.jpg");
  await waitFor(() =>
    expect(screen.queryByRole("link", { name: "Descargar" })).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("button", { name: "Quitar fondo" })).toBeEnabled();
});

test("permite arrastrar y soltar una imagen en el area de carga", () => {
  render(<ImageBackgroundRemover pollIntervalMs={10} />);

  const zone = screen.getByText("Archivo de imagen").closest("label");
  expect(zone).not.toBeNull();

  fireEvent.dragOver(zone!);
  expect(zone!.className).toContain("dropzone--drag");

  fireEvent.dragLeave(zone!);
  expect(zone!.className).not.toContain("dropzone--drag");

  const file = new File(["datos"], "soltada.png", { type: "image/png" });
  fireEvent.drop(zone!, { dataTransfer: { files: [file] } });

  expect(screen.getByText("soltada.png")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Quitar fondo" })).toBeEnabled();
});

test("permite pegar una imagen copiada", () => {
  render(<ImageBackgroundRemover pollIntervalMs={10} />);

  const file = new File(["datos"], "pegada.png", { type: "image/png" });
  fireEvent.paste(window, {
    clipboardData: {
      items: [{ kind: "file", type: "image/png", getAsFile: () => file }],
      files: [file],
    },
  });

  expect(screen.getByText("pegada.png")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Quitar fondo" })).toBeEnabled();
});

test("muestra una vista previa de la imagen elegida", () => {
  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  chooseFile();

  const preview = screen.getByRole("img", { name: "Imagen original" });
  expect(preview).toHaveAttribute("src", "blob:mock-url");
});

test("muestra la vista previa del resultado cuando termina", async () => {
  mockFetch((url) => {
    if (url.endsWith("/api/v1/images/remove-background")) {
      return { status: 202, body: { job_id: "abc", status: "queued" } };
    }
    return { status: 200, body: { job_id: "abc", status: "done" } };
  });

  render(<ImageBackgroundRemover pollIntervalMs={10} />);
  chooseFile();
  fireEvent.click(screen.getByRole("button", { name: "Quitar fondo" }));

  const result = await screen.findByRole("img", { name: "Resultado sin fondo" });
  expect(result).toHaveAttribute("src", "/api/v1/jobs/abc/download");
  expect(screen.getByRole("img", { name: "Imagen original" })).toBeInTheDocument();
});
