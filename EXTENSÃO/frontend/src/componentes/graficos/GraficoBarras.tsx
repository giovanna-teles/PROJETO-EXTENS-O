import { useId, useState } from "react";

import { formatarMoeda } from "../../utilitarios/formatacao";

/**
 * Gráfico de barras de UMA série (ex.: faturamento por mês).
 * - Uma cor só (a da marca, validada contra o fundo); o título nomeia a série — sem legenda.
 * - Barras finas (≤ 24 px), ponta arredondada de 4 px e base reta, 2 px de folga entre elas.
 * - Grade e eixos em cinza discreto; rótulo direto só no maior valor.
 * - Passar o mouse (ou focar pelo teclado) mostra o valor de cada barra.
 * - Acessível: o SVG tem descrição, e uma tabela com os mesmos dados fica disponível.
 */
export interface PontoGrafico {
  rotulo: string; // eixo (ex.: "nov")
  rotuloLongo: string; // dica e tabela (ex.: "novembro de 2026")
  valor: number; // centavos
}

const ALTURA = 220;
const MARGEM = { topo: 24, direita: 8, base: 28, esquerda: 64 };
const BARRA_MAXIMA = 24;
const COR = "#1f3d7a"; // primária da marca (azul-marinho) — contraste 10.9:1 com o fundo branco
const GRADE = "#e2e8f0";
const TEXTO_SECUNDARIO = "#475569";

function compacto(centavos: number): string {
  const reais = centavos / 100;
  if (reais >= 1_000_000) return `R$ ${(reais / 1_000_000).toFixed(1).replace(".", ",")} mi`;
  if (reais >= 1_000) return `R$ ${(reais / 1_000).toFixed(1).replace(".", ",")} mil`;
  return `R$ ${Math.round(reais)}`;
}

function escala(maximo: number): number[] {
  if (maximo <= 0) return [0];
  const bruto = maximo / 4;
  const magnitude = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((p) => p >= bruto) ?? bruto;
  return Array.from({ length: Math.ceil(maximo / passo) + 1 }, (_, i) => i * passo);
}

export function GraficoBarras({
  titulo,
  pontos,
  largura = 640,
}: {
  titulo: string;
  pontos: PontoGrafico[];
  largura?: number;
}) {
  const id = useId();
  const [ativo, setAtivo] = useState<number | null>(null);
  const [mostrarTabela, setMostrarTabela] = useState(false);
  const maximo = Math.max(0, ...pontos.map((p) => p.valor));
  const marcas = escala(maximo);
  const topo = marcas[marcas.length - 1] || 1;
  const areaLargura = largura - MARGEM.esquerda - MARGEM.direita;
  const areaAltura = ALTURA - MARGEM.topo - MARGEM.base;
  const faixa = areaLargura / Math.max(pontos.length, 1);
  const barra = Math.min(BARRA_MAXIMA, Math.max(faixa - 2, 2));
  const y = (v: number) => MARGEM.topo + areaAltura - (v / topo) * areaAltura;
  const indiceMaximo = maximo > 0 ? pontos.findIndex((p) => p.valor === maximo) : -1;
  const total = pontos.reduce((s, p) => s + p.valor, 0);
  const pontoAtivo = ativo !== null ? pontos[ativo] : undefined;

  return (
    <figure className="space-y-2">
      <figcaption id={`${id}-titulo`} className="font-semibold text-slate-800">
        {titulo}
      </figcaption>
      <p id={`${id}-desc`} className="sr-only">{`Total ${formatarMoeda(total)}. Maior valor: ${
        indiceMaximo >= 0
          ? `${pontos[indiceMaximo]?.rotuloLongo}, ${formatarMoeda(maximo)}`
          : "nenhuma venda"
      }. A tabela com todos os valores está logo abaixo.`}</p>
      <div className="relative overflow-x-auto">
        <svg
          role="img"
          aria-labelledby={`${id}-titulo`}
          aria-describedby={`${id}-desc`}
          viewBox={`0 0 ${largura} ${ALTURA}`}
          className="h-auto w-full min-w-[480px]"
          onMouseLeave={() => setAtivo(null)}
        >
          {marcas.map((m) => (
            <g key={m}>
              <line
                x1={MARGEM.esquerda}
                x2={largura - MARGEM.direita}
                y1={y(m)}
                y2={y(m)}
                stroke={GRADE}
                strokeWidth={1}
              />
              <text
                x={MARGEM.esquerda - 6}
                y={y(m) + 4}
                textAnchor="end"
                fontSize={11}
                fill={TEXTO_SECUNDARIO}
              >
                {compacto(m)}
              </text>
            </g>
          ))}
          {pontos.map((p, i) => {
            const centro = MARGEM.esquerda + faixa * i + faixa / 2;
            const altura = Math.max(y(0) - y(p.valor), p.valor > 0 ? 2 : 0);
            const raio = Math.min(4, altura);
            const x0 = centro - barra / 2;
            const yTopo = y(0) - altura;
            // Ponta arredondada (4 px) em cima, base reta.
            const caminho =
              altura > 0
                ? `M${x0},${y(0)} V${yTopo + raio} Q${x0},${yTopo} ${x0 + raio},${yTopo} ` +
                  `H${x0 + barra - raio} Q${x0 + barra},${yTopo} ${x0 + barra},${yTopo + raio} ` +
                  `V${y(0)} Z`
                : "";
            return (
              <g key={p.rotuloLongo}>
                {/* Área de toque maior que a barra (faixa inteira). */}
                <rect
                  x={MARGEM.esquerda + faixa * i}
                  y={MARGEM.topo}
                  width={faixa}
                  height={areaAltura}
                  fill="transparent"
                  onMouseEnter={() => setAtivo(i)}
                />
                {caminho && (
                  <path
                    d={caminho}
                    fill={COR}
                    opacity={ativo === null || ativo === i ? 1 : 0.55}
                    pointerEvents="none"
                  />
                )}
                {(pontos.length <= 12 || i % 5 === 0 || i === pontos.length - 1) && (
                  <text
                    x={centro}
                    y={ALTURA - 8}
                    textAnchor="middle"
                    fontSize={11}
                    fill={TEXTO_SECUNDARIO}
                  >
                    {p.rotulo}
                  </text>
                )}
                {i === indiceMaximo && (
                  <text
                    x={centro}
                    y={yTopo - 6}
                    textAnchor="middle"
                    fontSize={11}
                    fontWeight={600}
                    fill="#0f172a"
                  >
                    {compacto(p.valor)}
                  </text>
                )}
              </g>
            );
          })}
          <line
            x1={MARGEM.esquerda}
            x2={largura - MARGEM.direita}
            y1={y(0)}
            y2={y(0)}
            stroke="#94a3b8"
            strokeWidth={1}
          />
          {maximo === 0 && (
            <text
              x={MARGEM.esquerda + areaLargura / 2}
              y={MARGEM.topo + areaAltura / 2}
              textAnchor="middle"
              fontSize={14}
              fill={TEXTO_SECUNDARIO}
            >
              Nenhuma venda no período
            </text>
          )}
        </svg>
        {pontoAtivo && ativo !== null && (
          <div
            role="status"
            className="pointer-events-none absolute top-0 rounded-lg bg-slate-900 px-3 py-2 text-sm text-white shadow-lg"
            style={{
              left: `${((MARGEM.esquerda + faixa * ativo + faixa / 2) / largura) * 100}%`,
              transform: "translateX(-50%)",
            }}
          >
            <span className="block text-slate-200">{pontoAtivo.rotuloLongo}</span>
            <strong>{formatarMoeda(pontoAtivo.valor)}</strong>
          </div>
        )}
      </div>
      <button
        type="button"
        onClick={() => setMostrarTabela((m) => !m)}
        aria-expanded={mostrarTabela}
        className="text-sm font-semibold text-primaria-700 underline"
      >
        {mostrarTabela ? "Ocultar tabela" : "Ver como tabela"}
      </button>
      {mostrarTabela && (
        <table className="w-full max-w-md text-left text-sm">
          <caption className="sr-only">{titulo}</caption>
          <thead>
            <tr className="text-slate-700">
              <th scope="col" className="py-1">
                Período
              </th>
              <th scope="col" className="py-1 text-right">
                Valor
              </th>
            </tr>
          </thead>
          <tbody>
            {pontos.map((p) => (
              <tr key={p.rotuloLongo} className="border-t border-slate-200">
                <th scope="row" className="py-1 font-normal">
                  {p.rotuloLongo}
                </th>
                <td className="py-1 text-right">{formatarMoeda(p.valor)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </figure>
  );
}
