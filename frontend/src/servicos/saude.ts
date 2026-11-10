import { requisitar } from "./api";

export interface RespostaSaude {
  status: "ok" | "degradado";
  versao: string;
  banco: "ok" | "indisponivel";
}

export function buscarSaude(signal?: AbortSignal) {
  return requisitar<RespostaSaude>("/saude", { signal });
}
