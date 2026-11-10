import { useState } from "react";
import { Link, useParams } from "react-router";

import { Disponibilidade } from "../../componentes/catalogo/Disponibilidade";
import { ImagemProduto } from "../../componentes/catalogo/ImagemProduto";
import { Preco, SeloPromocao } from "../../componentes/catalogo/Preco";
import { Alerta } from "../../componentes/ui/Alerta";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { catalogo } from "../../servicos/catalogo";
import type { ProdutoDetalhe } from "../../servicos/tiposCatalogo";
import { formatarDataHora } from "../../utilitarios/formatacao";

const NOMES_MEDIDA: Record<string, string> = {
  INTERNO: "interno (Li)",
  PRIMITIVO: "primitivo (Lp/Ld)",
  EXTERNO: "externo (La)",
};
const NOMES_APLICACAO: Record<string, string> = {
  INDUSTRIAL: "Industrial",
  AGRICOLA: "Agrícola",
  AUTOMOTIVA: "Automotiva",
  LINHA_BRANCA: "Linha branca",
  OUTRA: "Outra",
};

const numero = (valor: number | null, unidade: string) =>
  valor === null ? null : `${valor.toLocaleString("pt-BR")} ${unidade}`;

/** Ficha técnica: mostra só o que foi preenchido para este tipo de correia. */
function fichaTecnica(p: ProdutoDetalhe): [string, string][] {
  const linhas: [string, string | null][] = [
    ["Marca", p.marca],
    ["Código do fabricante", p.codigo_fabricante],
    ["Perfil", p.perfil],
    [
      "Comprimento",
      p.comprimento_mm === null
        ? null
        : `${p.comprimento_mm.toLocaleString("pt-BR")} mm${p.tipo_medida_comprimento ? ` — ${NOMES_MEDIDA[p.tipo_medida_comprimento] ?? ""}` : ""}`,
    ],
    ["Largura", numero(p.largura_mm, "mm")],
    ["Altura / espessura", numero(p.altura_mm, "mm")],
    ["Passo", numero(p.passo_mm, "mm")],
    ["Número de dentes", p.numero_dentes?.toString() ?? null],
    ["Número de nervuras", p.numero_nervuras?.toString() ?? null],
    ["Número de bandas", p.numero_bandas?.toString() ?? null],
    ["Material", p.material],
    ["Cordonel (tração)", p.material_cordonel],
    [
      "Temperatura de operação",
      p.temperatura_min_c !== null && p.temperatura_max_c !== null
        ? `${p.temperatura_min_c} °C a ${p.temperatura_max_c} °C`
        : null,
    ],
    ["Velocidade máxima", numero(p.velocidade_max_ms, "m/s")],
    ["Resistente a óleo", p.resistente_oleo ? "Sim" : null],
    ["Resistente ao calor", p.resistente_calor ? "Sim" : null],
    ["Antiestática", p.antiestatica ? "Sim" : null],
    ["Norma técnica", p.norma_tecnica],
    ["Aplicação", NOMES_APLICACAO[p.aplicacao] ?? p.aplicacao],
    ["Equivalências", p.referencias_cruzadas],
    ["Peso", numero(p.peso_gramas, "g")],
    ...Object.entries(p.especificacoes_extras ?? {}),
  ];
  return linhas.filter((linha): linha is [string, string] => Boolean(linha[1]));
}

function Galeria({ produto }: { produto: ProdutoDetalhe }) {
  const [selecionada, setSelecionada] = useState(0);
  const imagem = produto.imagens[selecionada] ?? null;
  return (
    <div>
      <div className="overflow-hidden rounded-xl bg-white shadow-sm">
        <ImagemProduto imagem={imagem} nomeProduto={produto.nome} prioridade />
      </div>
      {produto.imagens.length > 1 && (
        <ul className="mt-3 flex flex-wrap gap-2" aria-label="Outras fotos">
          {produto.imagens.map((foto, indice) => (
            <li key={foto.url}>
              <button
                type="button"
                onClick={() => setSelecionada(indice)}
                aria-pressed={indice === selecionada}
                className={`h-16 w-16 overflow-hidden rounded-lg border-2 bg-white ${
                  indice === selecionada ? "border-primaria-600" : "border-transparent"
                }`}
              >
                <img
                  src={foto.url}
                  alt={`Ver foto: ${foto.texto_alternativo}`}
                  className="h-full w-full object-contain"
                />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function PaginaProduto() {
  const { slug = "" } = useParams();
  const {
    dados: produto,
    erro,
    carregando,
  } = useCarregar((s) => catalogo.produto(slug, s), [slug]);
  useTituloPagina(produto?.nome ?? "Produto");

  if (carregando) return <Carregando />;
  if (erro || !produto) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-4 py-12">
        <Alerta tipo="erro">{erro ?? "Produto não encontrado."}</Alerta>
        <Link to="/catalogo" className="font-semibold text-primaria-600 underline">
          Voltar ao catálogo
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <nav aria-label="Você está em" className="text-sm text-slate-600">
        <ol className="flex flex-wrap gap-1">
          <li>
            <Link to="/catalogo" className="underline">
              Catálogo
            </Link>{" "}
            /
          </li>
          <li>
            <Link to={`/catalogo?categoria=${produto.categoria_slug}`} className="underline">
              {produto.categoria}
            </Link>{" "}
            /
          </li>
          <li aria-current="page">{produto.nome}</li>
        </ol>
      </nav>

      <div className="mt-4 grid gap-8 md:grid-cols-2">
        <Galeria produto={produto} />
        <div className="space-y-4">
          {produto.em_promocao && <SeloPromocao />}
          <h1 className="text-3xl font-bold text-primaria-900">{produto.nome}</h1>
          <p className="text-slate-600">
            Código: {produto.sku} · {produto.marca}
          </p>
          <Preco
            grande
            precoVenda={produto.preco_venda_centavos}
            precoAtual={produto.preco_atual_centavos}
            emPromocao={produto.em_promocao}
          />
          {produto.em_promocao && produto.promocao_fim_em && (
            <p className="text-sm text-slate-700">
              Promoção válida até {formatarDataHora(produto.promocao_fim_em)}.
            </p>
          )}
          <Disponibilidade quantidade={produto.estoque_disponivel} />
          <div className="rounded-xl bg-primaria-50 p-4 text-primaria-900">
            <p className="font-semibold">Compra online em breve</p>
            <p className="text-sm">
              O carrinho, o cálculo de frete pelo CEP e o pagamento chegam nas próximas etapas.
            </p>
          </div>
          {produto.descricao && (
            <section aria-labelledby="titulo-descricao">
              <h2 id="titulo-descricao" className="text-xl font-bold text-primaria-900">
                Descrição
              </h2>
              <p className="mt-2 whitespace-pre-line text-slate-800">{produto.descricao}</p>
            </section>
          )}
        </div>
      </div>

      <section aria-labelledby="titulo-ficha" className="mt-10">
        <h2 id="titulo-ficha" className="text-2xl font-bold text-primaria-900">
          Ficha técnica
        </h2>
        <div className="mt-4 overflow-x-auto rounded-xl bg-white shadow-sm">
          <table className="w-full text-left">
            <caption className="sr-only">Especificações de {produto.nome}</caption>
            <tbody>
              {fichaTecnica(produto).map(([nome, valor]) => (
                <tr key={nome} className="border-t border-slate-200 first:border-t-0">
                  <th
                    scope="row"
                    className="w-1/3 bg-slate-50 px-4 py-2 font-semibold text-slate-700"
                  >
                    {nome}
                  </th>
                  <td className="px-4 py-2">{valor}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
