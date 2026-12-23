/** Mensajes para los errores de seguridad comunes a todas las herramientas. */
export function securityFailureMessage(code: string | null | undefined): string | undefined {
  if (code === "file_too_complex") {
    return "El archivo es demasiado grande o complejo para procesarlo.";
  }
  if (code === "timeout") {
    return "La conversion tardo demasiado y se detuvo.";
  }
  if (code === "password_protected") {
    return "El archivo tiene contraseña. Quítasela y vuelve a subirlo.";
  }
  return undefined;
}
