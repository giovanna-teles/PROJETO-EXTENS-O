import { useEffect, useRef } from "react";
import type { ReactNode } from "react";

type Tipo = "erro" | "sucesso" | "info" | "aviso";

const ESTILOS: Record<Tipo, string> = {
  erro: "border-red-200 bg-red-50 text-red-900",
  sucesso: "border-green-200 bg-green-50 text-green-900",
  info: "border-primaria-200 bg-primaria-50 text-primaria-900",
  aviso: "border-amber-200 bg-amber-50 text-slate-900",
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
      className={`rounded-lg border px-4 py-3 text-sm leading-relaxed ${ESTILOS[tipo]}`}
    >
      {children}
    </div>
  );
}
