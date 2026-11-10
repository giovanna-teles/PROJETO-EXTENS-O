import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

type Tipo = "erro" | "sucesso" | "info" | "aviso";

const ESTILOS: Record<Tipo, string> = {
  erro: "border-perigo-700 bg-red-50 text-red-900",
  sucesso: "border-sucesso-700 bg-sucesso-100 text-green-900",
  info: "border-primaria-600 bg-primaria-50 text-primaria-900",
  aviso: "border-secundaria-500 bg-secundaria-100 text-slate-900",
};

interface PropsAlerta {
  tipo: Tipo;
  children: ReactNode;
  /** Move o foco para o alerta (útil após enviar um formulário). */
  focar?: boolean;
}

/**
 * Mensagem anunciada pelo leitor de tela: erros com role="alert" (interrompe a leitura),
 * demais com role="status" (anuncia sem interromper).
 */
export function Alerta({ tipo, children, focar = false }: PropsAlerta) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (focar) ref.current?.focus();
  }, [focar, children]);

  return (
    <div
      ref={ref}
      role={tipo === "erro" ? "alert" : "status"}
      tabIndex={focar ? -1 : undefined}
      className={`rounded-lg border-l-4 px-4 py-3 ${ESTILOS[tipo]}`}
    >
      {children}
    </div>
  );
}
