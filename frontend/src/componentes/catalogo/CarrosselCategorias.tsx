import { useEffect, useRef } from "react";
import { Link } from "react-router";

import type { CategoriaVitrine } from "../../servicos/tiposCatalogo";

/** Velocidade da rolagem automática, em pixels por segundo. */
const VELOCIDADE = 32;
/** Depois de usar as setas, a rolagem automática espera este tempo para voltar. */
const ESPERA_APOS_SETA_MS = 4000;

function ListaCategorias({
  categorias,
  copia = false,
  refLista,
}: {
  categorias: CategoriaVitrine[];
  copia?: boolean;
  refLista?: React.Ref<HTMLUListElement>;
}) {
  return (
    <ul
      ref={refLista}
      // A cópia só existe para o "loop" visual: fica fora do leitor de tela e do Tab.
      aria-hidden={copia || undefined}
      inert={copia || undefined}
      className="flex shrink-0 gap-3 pr-3"
    >
      {categorias.map((c) => (
        <li key={c.slug} data-cartao className="w-72 shrink-0">
          <Link
            to={`/catalogo?categoria=${c.slug}`}
            className="group flex h-full items-center gap-3.5 rounded-2xl border border-white/10 bg-white/[0.06] p-2.5 pr-4 backdrop-blur-sm transition-colors hover:border-white/25 hover:bg-white/[0.12]"
          >
            <span className="h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-white/10 ring-1 ring-white/10">
              {c.imagem && (
                <img
                  src={c.imagem.url}
                  alt=""
                  loading="lazy"
                  draggable={false}
                  className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-110"
                />
              )}
            </span>
            <span className="min-w-0 flex-1">
              <span className="line-clamp-2 text-sm leading-snug font-semibold text-white">
                {c.nome}
              </span>
              <span className="mt-0.5 block text-xs text-slate-300">
                {c.quantidade_produtos} produto(s)
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function Seta({ direcao, aoClicar }: { direcao: "anterior" | "proxima"; aoClicar: () => void }) {
  const anterior = direcao === "anterior";
  return (
    <button
      type="button"
      onClick={aoClicar}
      className={`absolute top-1/2 z-20 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full border border-white/15 bg-primaria-950/80 text-white shadow-lg backdrop-blur transition-colors hover:border-white/40 hover:bg-primaria-800 ${
        anterior ? "left-0" : "right-0"
      }`}
    >
      <span className="sr-only">{anterior ? "Categorias anteriores" : "Próximas categorias"}</span>
      <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none">
        <path
          d={anterior ? "M15 6l-6 6 6 6" : "M9 6l6 6-6 6"}
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </button>
  );
}

/**
 * Faixa de categorias que rola sozinha, em loop infinito, com setas para avançar e voltar.
 *
 * Acessibilidade (WCAG 2.2.2): a rolagem para enquanto o mouse ou o foco do teclado estão na
 * faixa, ao usar as setas, e não acontece para quem pediu menos animação no sistema.
 */
export function CarrosselCategorias({ categorias }: { categorias: CategoriaVitrine[] }) {
  const refTrilho = useRef<HTMLDivElement>(null);
  const refLista = useRef<HTMLUListElement>(null);
  const refJanela = useRef<HTMLDivElement>(null);
  const estado = useRef({ posicao: 0, alvo: null as number | null, pausado: false, ate: 0 });

  useEffect(() => {
    const menosMovimento = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    let quadro = 0;
    let anterior = performance.now();
    const passo = (agora: number) => {
      const dt = Math.min((agora - anterior) / 1000, 0.1);
      anterior = agora;
      const s = estado.current;
      const metade = refLista.current?.offsetWidth ?? 0;
      if (metade > 0) {
        if (s.alvo !== null) {
          const falta = s.alvo - s.posicao;
          if (menosMovimento || Math.abs(falta) < 0.5) {
            s.posicao = s.alvo;
            s.alvo = null;
          } else {
            s.posicao += falta * Math.min(1, dt * 9);
          }
        } else if (!menosMovimento && !s.pausado && agora > s.ate) {
          s.posicao += VELOCIDADE * dt;
        }
        // Mantém a posição dentro da primeira cópia (é isso que fecha o loop sem "pulo").
        const ajuste = Math.floor(s.posicao / metade) * metade;
        if (ajuste !== 0) {
          s.posicao -= ajuste;
          if (s.alvo !== null) s.alvo -= ajuste;
        }
        if (refTrilho.current) {
          refTrilho.current.style.transform = `translate3d(${-s.posicao}px, 0, 0)`;
        }
      }
      quadro = requestAnimationFrame(passo);
    };
    quadro = requestAnimationFrame(passo);

    // Pausa enquanto o mouse ou o foco do teclado estão na faixa.
    const janela = refJanela.current;
    const pausar = () => (estado.current.pausado = true);
    const retomar = () => (estado.current.pausado = false);
    const eventos = [
      ["mouseenter", pausar],
      ["mouseleave", retomar],
      ["focusin", pausar],
      ["focusout", retomar],
    ] as const;
    eventos.forEach(([nome, fn]) => janela?.addEventListener(nome, fn));
    return () => {
      cancelAnimationFrame(quadro);
      eventos.forEach(([nome, fn]) => janela?.removeEventListener(nome, fn));
    };
  }, []);

  const mover = (sentido: 1 | -1) => {
    const s = estado.current;
    const cartao = refLista.current?.querySelector<HTMLElement>("[data-cartao]");
    const largura = (cartao?.offsetWidth ?? 288) + 12;
    const base = s.alvo ?? s.posicao;
    // Encaixa no início de um cartão, para a faixa parar alinhada.
    s.alvo =
      (sentido > 0 ? Math.floor(base / largura) + 1 : Math.ceil(base / largura) - 1) * largura;
    s.ate = performance.now() + ESPERA_APOS_SETA_MS;
  };

  return (
    <div className="relative px-12">
      <Seta direcao="anterior" aoClicar={() => mover(-1)} />
      <div
        ref={refJanela}
        className="overflow-hidden [mask-image:linear-gradient(to_right,transparent,black_5%,black_95%,transparent)]"
      >
        <div ref={refTrilho} className="flex w-max py-1 will-change-transform">
          <ListaCategorias categorias={categorias} refLista={refLista} />
          <ListaCategorias categorias={categorias} copia />
        </div>
      </div>
      <Seta direcao="proxima" aoClicar={() => mover(1)} />
    </div>
  );
}
