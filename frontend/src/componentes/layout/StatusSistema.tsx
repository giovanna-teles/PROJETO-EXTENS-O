import { useEffect, useState } from "react";

import { buscarSaude } from "../../servicos/saude";

type Estado = "verificando" | "online" | "instavel" | "offline";

const TEXTOS: Record<Estado, string> = {
  verificando: "Verificando…",
  online: "Online",
  instavel: "Instável",
  offline: "Fora do ar",
};

const CORES: Record<Estado, string> = {
  verificando: "bg-slate-400",
  online: "bg-sucesso-500",
  instavel: "bg-secundaria-400",
  offline: "bg-red-500",
};

/** Mostra se a API e o banco estão respondendo (endpoint /api/v1/saude). */
export function StatusSistema() {
  const [estado, setEstado] = useState<Estado>("verificando");

  useEffect(() => {
    const controle = new AbortController();
    buscarSaude(controle.signal)
      .then((saude) => setEstado(saude.status === "ok" ? "online" : "instavel"))
      .catch((erro: unknown) => {
        if (!(erro instanceof DOMException && erro.name === "AbortError")) setEstado("offline");
      });
    return () => controle.abort();
  }, []);

  return (
    <p role="status" className="flex items-center gap-2" data-testid="status-sistema">
      <span
        aria-hidden="true"
        className={`inline-block h-2.5 w-2.5 rounded-full ${CORES[estado]}`}
      />
      <span>Status do sistema: {TEXTOS[estado]}</span>
    </p>
  );
}
