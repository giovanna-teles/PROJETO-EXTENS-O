import type { ImagemPublica } from "../../servicos/tiposCatalogo";

/** Foto do produto, ou um desenho neutro quando ainda não há foto cadastrada. */
export function ImagemProduto({
  imagem,
  nomeProduto,
  className = "",
  prioridade = false,
}: {
  imagem: ImagemPublica | null | undefined;
  nomeProduto: string;
  className?: string;
  prioridade?: boolean;
}) {
  if (imagem) {
    return (
      <img
        src={imagem.url}
        alt={imagem.texto_alternativo}
        loading={prioridade ? "eager" : "lazy"}
        decoding="async"
        className={`aspect-square w-full bg-slate-50 object-cover ${className}`}
      />
    );
  }
  return (
    <div
      role="img"
      aria-label={`${nomeProduto} — foto ainda não disponível`}
      className={`flex aspect-square w-full items-center justify-center bg-slate-100 ${className}`}
    >
      <svg viewBox="0 0 64 64" className="h-1/2 w-1/2 text-slate-400" aria-hidden="true">
        <ellipse
          cx="32"
          cy="32"
          rx="26"
          ry="14"
          fill="none"
          stroke="currentColor"
          strokeWidth="5"
        />
        <ellipse cx="32" cy="32" rx="18" ry="8" fill="none" stroke="currentColor" strokeWidth="2" />
      </svg>
    </div>
  );
}
