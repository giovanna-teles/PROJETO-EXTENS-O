import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router";

import { ResumoValores } from "../../componentes/carrinho/ResumoValores";
import { SimuladorFrete } from "../../componentes/carrinho/SimuladorFrete";
import { ImagemProduto } from "../../componentes/catalogo/ImagemProduto";
import { Campo } from "../../componentes/formulario/Campo";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarrinho } from "../../contexto/CarrinhoContexto";
import { useSessao } from "../../contexto/SessaoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import type { ItemCarrinho } from "../../servicos/carrinho";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarMoeda } from "../../utilitarios/formatacao";

function LinhaItem({ item, aoErro }: { item: ItemCarrinho; aoErro: (texto: string) => void }) {
  const { definirQuantidade } = useCarrinho();
  const [ocupado, setOcupado] = useState(false);

  const alterar = async (quantidade: number) => {
    setOcupado(true);
    try {
      await definirQuantidade(item.produto_id, quantidade);
    } catch (falha) {
      aoErro(mensagemErro(falha));
    } finally {
      setOcupado(false);
    }
  };

  return (
    <li className="flex flex-col gap-3 rounded-xl bg-white p-5 shadow-sm sm:flex-row">
      <div className="w-24 shrink-0">
        <ImagemProduto imagem={item.imagem} nomeProduto={item.nome} />
      </div>
      <div className="flex-1 space-y-1">
        <h3 className="font-semibold text-primaria-900">
          <Link to={`/produto/${item.slug}`} className="hover:underline">
            {item.nome}
          </Link>
        </h3>
        <p className="text-sm text-slate-600">Código: {item.sku}</p>
        <p className="text-sm">
          {formatarMoeda(item.preco_final_unitario_centavos)} cada
          {item.percentual_desconto_quantidade > 0 && (
            <span className="ml-2 font-semibold text-sucesso-700">
              ({item.percentual_desconto_quantidade}% off por quantidade)
            </span>
          )}
        </p>
        {item.aviso && <p className="font-semibold text-perigo-700">{item.aviso}</p>}
      </div>
      <div className="flex items-center gap-2 sm:flex-col sm:items-end">
        <div className="flex items-center" role="group" aria-label={`Quantidade de ${item.nome}`}>
          <button
            type="button"
            className="h-9 w-9 rounded-l-lg border border-slate-400 font-bold disabled:opacity-40"
            disabled={ocupado || item.quantidade_solicitada <= 1}
            onClick={() => alterar(item.quantidade_solicitada - 1)}
            aria-label="Diminuir"
          >
            −
          </button>
          <output
            className="flex h-9 w-12 items-center justify-center border-y border-slate-400"
            aria-live="polite"
          >
            {item.quantidade_solicitada}
          </output>
          <button
            type="button"
            className="h-9 w-9 rounded-r-lg border border-slate-400 font-bold disabled:opacity-40"
            disabled={ocupado || item.quantidade_solicitada >= item.estoque_disponivel}
            onClick={() => alterar(item.quantidade_solicitada + 1)}
            aria-label="Aumentar"
          >
            +
          </button>
        </div>
        <p className="font-bold">{formatarMoeda(item.total_centavos)}</p>
        <button
          type="button"
          className="text-sm font-semibold text-perigo-700 underline"
          disabled={ocupado}
          onClick={() => alterar(0)}
        >
          Remover <span className="sr-only">{item.nome}</span>
        </button>
      </div>
    </li>
  );
}

function FormularioCupom() {
  const { resumo, aplicarCupom, removerCupom } = useCarrinho();
  const { usuario } = useSessao();
  const [codigo, setCodigo] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (!usuario) {
    return (
      <p className="text-sm text-slate-700">
        Tem um cupom?{" "}
        <Link to="/entrar?voltar=%2Fcarrinho" className="font-semibold underline">
          Entre na sua conta
        </Link>{" "}
        para usar.
      </p>
    );
  }
  if (resumo?.cupom) {
    return (
      <p className="text-sm">
        Cupom <strong>{resumo.cupom.codigo}</strong> aplicado: {resumo.cupom.descricao}.{" "}
        <button
          type="button"
          className="font-semibold text-perigo-700 underline"
          onClick={() => void removerCupom()}
        >
          Remover cupom
        </button>
      </p>
    );
  }
  const aplicar = async (evento: FormEvent) => {
    evento.preventDefault();
    setEnviando(true);
    setErro(null);
    try {
      await aplicarCupom(codigo);
      setCodigo("");
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setEnviando(false);
    }
  };
  return (
    <form onSubmit={aplicar} aria-label="Aplicar cupom" className="flex items-end gap-2">
      <Campo
        rotulo="Cupom de desconto"
        value={codigo}
        onChange={(e) => setCodigo(e.target.value.toUpperCase())}
        erro={erro ?? resumo?.cupom_erro ?? undefined}
        maxLength={30}
        className="flex-1"
      />
      <Botao
        type="submit"
        variante="fantasma"
        carregando={enviando}
        disabled={codigo.trim().length < 3}
      >
        Aplicar
      </Botao>
    </form>
  );
}

export function PaginaCarrinho() {
  useTituloPagina("Carrinho");
  const { resumo, carregando } = useCarrinho();
  const { usuario } = useSessao();
  const navegar = useNavigate();
  const [erro, setErro] = useState<string | null>(null);

  if (carregando && !resumo) return <Carregando texto="Carregando carrinho…" />;
  const itens = resumo?.itens ?? [];

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Carrinho
      </h1>
      {erro && (
        <div className="mt-4">
          <Alerta tipo="erro" focar>
            {erro}
          </Alerta>
        </div>
      )}
      {!resumo || itens.length === 0 ? (
        <div className="mt-6 rounded-xl bg-white p-8 text-center shadow-sm">
          <p className="text-lg text-slate-700">Seu carrinho está vazio.</p>
          <Link
            to="/catalogo"
            className="mt-4 inline-block rounded-lg bg-primaria-600 px-5 py-2.5 font-semibold text-white"
          >
            Ver catálogo
          </Link>
        </div>
      ) : (
        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          <section aria-labelledby="titulo-itens" className="space-y-3 lg:col-span-2">
            <h2 id="titulo-itens" className="sr-only">
              Itens
            </h2>
            {resumo.possui_ajustes && (
              <Alerta tipo="aviso">
                A disponibilidade de alguns itens mudou. Confira as quantidades.
              </Alerta>
            )}
            <ul className="space-y-3">
              {itens.map((item) => (
                <LinhaItem key={item.produto_id} item={item} aoErro={setErro} />
              ))}
            </ul>
            <SimuladorFrete
              itens={itens
                .filter((i) => i.quantidade > 0)
                .map((i) => ({ produto_id: i.produto_id, quantidade: i.quantidade }))}
            />
          </section>

          <aside
            aria-labelledby="titulo-resumo"
            className="h-fit space-y-4 rounded-xl bg-white p-5 shadow-sm"
          >
            <h2 id="titulo-resumo" className="text-lg font-semibold text-slate-900">
              Resumo
            </h2>
            <FormularioCupom />
            <ResumoValores resumo={resumo} />
            {resumo.falta_para_frete_gratis_centavos !== null &&
              resumo.falta_para_frete_gratis_centavos > 0 && (
                <p className="rounded-lg bg-secundaria-100 p-3 text-sm text-slate-900">
                  Faltam <strong>{formatarMoeda(resumo.falta_para_frete_gratis_centavos)}</strong>{" "}
                  para ganhar frete grátis.
                </p>
              )}
            {resumo.falta_para_frete_gratis_centavos === 0 && (
              <p className="rounded-lg bg-sucesso-100 p-3 text-sm font-semibold text-green-900">
                Você ganhou frete grátis!
              </p>
            )}
            <Botao
              className="w-full"
              disabled={resumo.quantidade_total === 0}
              onClick={() => navegar(usuario ? "/checkout" : "/entrar?voltar=%2Fcheckout")}
            >
              Continuar para a entrega
            </Botao>
            {!usuario && (
              <p className="text-center text-sm text-slate-600">
                Você vai entrar ou criar sua conta no próximo passo.
              </p>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
