import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen } from "@testing-library/react";
import ThemeToggle from "./ThemeToggle";
import { THEME_BACKGROUND, THEME_STORAGE_KEY } from "./theme";

function mockSystem(dark: boolean) {
  window.matchMedia = ((query: string) => ({
    matches: dark && query.includes("dark"),
    media: query,
    onchange: null,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}

const currentTheme = () => document.documentElement.dataset.theme;

afterEach(() => {
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  document.head.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.remove());
});

test("sin preferencia guardada sigue al sistema", () => {
  mockSystem(true);
  render(<ThemeToggle />);
  expect(currentTheme()).toBe("dark");
});

test("pulsar Tema oscuro cambia el tema, lo marca activo y lo guarda", () => {
  mockSystem(false);
  render(<ThemeToggle />);
  expect(currentTheme()).toBe("light");

  const button = screen.getByRole("button", { name: "Tema oscuro" });
  expect(button).toHaveAttribute("aria-pressed", "false");
  fireEvent.click(button);

  expect(currentTheme()).toBe("dark");
  expect(button).toHaveAttribute("aria-pressed", "true");
  expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
});

test("el tema elegido se recuerda aunque el sistema use modo claro", () => {
  mockSystem(false);
  window.localStorage.setItem(THEME_STORAGE_KEY, "dark");
  render(<ThemeToggle />);
  expect(currentTheme()).toBe("dark");
});

test("el script previo a la app aplica el tema guardado", () => {
  mockSystem(false);
  window.localStorage.setItem(THEME_STORAGE_KEY, "dark");
  const script = readFileSync(resolve(__dirname, "../../public/theme-init.js"), "utf8");
  new Function(script)();
  expect(currentTheme()).toBe("dark");

  const html = readFileSync(resolve(__dirname, "../../index.html"), "utf8");
  expect(html).toContain('<script src="/theme-init.js"></script>');
  expect(html.indexOf("theme-init.js")).toBeLessThan(html.indexOf("/src/main.tsx"));
});

test("theme-color usa el fondo del tema elegido", () => {
  mockSystem(false);
  render(<ThemeToggle />);
  const meta = () => document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
  expect(meta()?.content).toBe(THEME_BACKGROUND.light);

  fireEvent.click(screen.getByRole("button", { name: "Tema oscuro" }));
  expect(meta()?.content).toBe(THEME_BACKGROUND.dark);
});

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

test("el texto sobre amarillo es oscuro y con contraste AA en los dos temas", () => {
  const css = readFileSync(resolve(__dirname, "../index.css"), "utf8");
  const token = (name: string) => css.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`))?.[1];
  const marker = token("marker");
  const ink = token("on-marker");
  expect(marker).toBeDefined();
  expect(ink).toBeDefined();

  // El tema oscuro no redefine el amarillo ni su tinta.
  const dark = css.slice(css.indexOf('[data-theme="dark"]'));
  const darkBlock = dark.slice(0, dark.indexOf("}"));
  expect(darkBlock).not.toMatch(/--marker:|--on-marker:/);

  const [light, darker] = [luminance(marker!), luminance(ink!)].sort((a, b) => b - a);
  expect((light + 0.05) / (darker + 0.05)).toBeGreaterThanOrEqual(4.5);
});
