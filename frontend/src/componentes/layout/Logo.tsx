/**
 * Logo provisória (placeholder textual) — a arte oficial será enviada pela PO (pendência P-11).
 * Para trocar: substituir o conteúdo deste componente por <img src="..." alt="Elicibelts" />.
 *
 * `claro` = versão para fundo escuro (rodapé); o padrão é para fundo branco (cabeçalho).
 */
export function Logo({ claro = false }: { claro?: boolean }) {
  return (
    <span className="flex items-center gap-2.5 text-xl font-semibold tracking-tight">
      <svg aria-hidden="true" viewBox="0 0 32 32" className="h-8 w-8">
        <rect width="32" height="32" rx="8" fill={claro ? "#FFFFFF" : "#1F3D7A"} />
        <circle
          cx="11"
          cy="16"
          r="5"
          fill="none"
          stroke={claro ? "#1F3D7A" : "#FFFFFF"}
          strokeWidth="2.2"
        />
        <circle cx="22" cy="16" r="3" fill="none" stroke="#D4A72C" strokeWidth="2.2" />
        <path
          d="M11 11L22 13M11 21L22 19"
          stroke={claro ? "#1F3D7A" : "#FFFFFF"}
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </svg>
      <span className={claro ? "text-white" : "text-slate-900"}>
        Elici
        <span
          className={claro ? "font-medium text-secundaria-400" : "font-medium text-secundaria-700"}
        >
          belts
        </span>
      </span>
    </span>
  );
}
