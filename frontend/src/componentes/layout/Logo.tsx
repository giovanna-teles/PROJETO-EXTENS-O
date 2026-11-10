/**
 * Logo provisória (placeholder textual) — a arte oficial será enviada pela PO (pendência P-11).
 * Para trocar: substituir o conteúdo deste componente por <img src="..." alt="Elicibelts" />.
 */
export function Logo() {
  return (
    <span className="flex items-center gap-2 font-titulo text-2xl font-bold tracking-tight">
      <svg aria-hidden="true" viewBox="0 0 32 32" className="h-8 w-8">
        <rect width="32" height="32" rx="7" fill="#F5B700" />
        <path d="M8 11h14M8 16h10M8 21h14" stroke="#163A9E" strokeWidth="3" strokeLinecap="round" />
        <circle cx="24" cy="16" r="2.5" fill="#15803D" />
      </svg>
      <span>
        Elici<span className="text-secundaria-400">belts</span>
      </span>
    </span>
  );
}
