import type { ComponentProps } from "react";

type Variante = "primario" | "secundario" | "perigo" | "fantasma";

const CLASSES: Record<Variante, string> = {
  primario: "bg-primaria-600 text-white shadow-xs hover:bg-primaria-700",
  secundario: "bg-secundaria-400 text-slate-900 shadow-xs hover:bg-secundaria-500",
  perigo: "bg-perigo-700 text-white shadow-xs hover:bg-red-800",
  fantasma:
    "border border-slate-300 bg-white text-slate-800 shadow-xs hover:border-slate-400 hover:bg-slate-50",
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
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4.5 py-2.5 text-sm font-semibold tracking-[0.01em] transition-all duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60 ${CLASSES[variante]} ${className}`}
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
