import { existsSync } from "node:fs";
import path from "node:path";

/** Garante que o front-end foi compilado antes de iniciar os testes. */
export default function configuracaoGlobal() {
  const indice = path.resolve(import.meta.dirname, "..", "frontend", "dist", "index.html");
  if (!existsSync(indice)) {
    throw new Error(
      "Front-end não compilado. Rode 'npm run build' na pasta frontend (ou scripts/testar_tudo.ps1).",
    );
  }
}
