import type { ComponentProps } from "react";

type Variante = "primario" | "secundario" | "perigo" | "fantasma";

const CLASSES: Record<Variante, string> = {
  primario: "bg-primaria-600 text-white hover:bg-primaria-700",
  secundario: "bg-secundaria-400 text-slate-900 hover:bg-secundaria-500",
  perigo: "bg-perigo-700 text-white hover:bg-red-800",
  fantasma: "border border-primaria-600 bg-white text-primaria-700 hover:bg-primaria-50",
};

interface PropsBotao extends ComponentProps<"button"> {
  variante?: Variante;
  carregando?: boolean;
}

export function Botao({
  variante = "primario",
  carregando = false,
  disabled,
  children,
  className = "",
  type = "button",
  ...props
}: PropsBotao) {
  return (
    <button
      type={type}
      disabled={disabled || carregando}
      aria-busy={carregando || undefined}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-5 py-2.5 font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${CLASSES[variante]} ${className}`}
      {...props}
    >
      {carregando && (
        <span
          aria-hidden="true"
          className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
      {children}
    </button>
  );
}
