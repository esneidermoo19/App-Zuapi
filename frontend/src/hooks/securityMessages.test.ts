import { expect, test } from "vitest";
import { securityFailureMessage } from "./securityMessages";

test("traduce los errores de seguridad", () => {
  expect(securityFailureMessage("file_too_complex")).toMatch(/demasiado grande o complejo/);
  expect(securityFailureMessage("timeout")).toMatch(/tardo demasiado/);
  expect(securityFailureMessage("invalid_file")).toBeUndefined();
});
