import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ResumoValores } from "../../componentes/carrinho/ResumoValores";
import { PrecoFrete, prazoTexto } from "../../componentes/carrinho/SimuladorFrete";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarrinho } from "../../contexto/CarrinhoContexto";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { carrinhoApi } from "../../servicos/carrinho";
import type { ResumoCheckout } from "../../servicos/carrinho";
import { novaChaveIdempotencia, pedidosApi } from "../../servicos/pedidos";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarCep, formatarMoeda } from "../../utilitarios/formatacao";

/**
 * RF-CLI-11/12: endereço → entrega → pagamento → revisão → finalizar.
 * Tudo é recalculado no servidor; o navegador nunca envia preços ou totais.
 */
export function PaginaCheckout() {
  useTituloPagina("Finalizar compra");
  const [enderecoId, setEnderecoId] = useState<number | null>(null);
  const [opcaoFrete, setOpcaoFrete] = useState<string | null>(null);
  const [formaPagamento, setFormaPagamento] = useState<string | null>(null);
  const [finalizando, setFinalizando] = useState(false);
  const [erroFinalizar, setErroFinalizar] = useState<string | null>(null);
  // Uma chave por visita à página: duplo clique ou reenvio não geram dois pedidos.
  const [chave] = useState(novaChaveIdempotencia);
  const navegar = useNavigate();
  const [resumo, setResumo] = useState<ResumoCheckout | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  // Recalcula sempre que o carrinho muda (ex.: logo após o login, quando o carrinho do
  // navegador é unido ao da conta).
  const {
    resumo: carrinhoAtual,
    carregando: carregandoCarrinho,
    recarregar: recarregarCarrinho,
  } = useCarrinho();

  useEffect(() => {
    if (carregandoCarrinho || finalizando) return;
    let ativo = true;
    setCarregando(true);
    carrinhoApi
      .checkout(enderecoId, opcaoFrete, formaPagamento)
      .then((dados) => ativo && setResumo(dados))
      .catch((falha: unknown) => ativo && setErro(mensagemErro(falha)))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- "finalizando" só pausa a revisão
  }, [enderecoId, opcaoFrete, formaPagamento, carregandoCarrinho, carrinhoAtual]);

  if (!resumo)
    return carregando || carregandoCarrinho ? (
      <Carregando texto="Preparando seu pedido…" />
    ) : (
      <Alerta tipo="erro">{erro}</Alerta>
    );
  const { carrinho } = resumo;
  // A escolha aparece marcada na hora; o servidor confirma em seguida.
  const enderecoMarcado = enderecoId ?? resumo.endereco?.id ?? null;
  const freteMarcado = opcaoFrete ?? resumo.frete?.codigo ?? null;
  const formaMarcada = formaPagamento ?? resumo.forma_pagamento?.codigo ?? null;

  const finalizar = async () => {
    if (!resumo.endereco || !resumo.frete || !resumo.forma_pagamento) return;
    setFinalizando(true);
    setErroFinalizar(null);
    try {
      const pedido = await pedidosApi.criar({
        endereco_id: resumo.endereco.id,
        opcao_frete: resumo.frete.codigo,
        forma_pagamento: resumo.forma_pagamento.codigo,
        chave_idempotencia: chave,
      });
      void navegar(`/minha-conta/pedidos/${pedido.numero}`, {
        state: { pedidoCriado: true },
        replace: true,
      });
      void recarregarCarrinho(); // o carrinho foi esvaziado no servidor
    } catch (falha) {
      setErroFinalizar(mensagemErro(falha));
      setFinalizando(false);
    }
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        Finalizar compra
      </h1>
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section aria-labelledby="titulo-endereco" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-endereco" className="text-lg font-semibold text-slate-900">
              1. Endereço de entrega
            </h2>
            {resumo.enderecos.length === 0 ? (
              <p className="mt-2">
                Você ainda não tem endereço cadastrado.{" "}
                <Link
                  to="/minha-conta/enderecos"
                  className="font-semibold text-primaria-700 underline"
                >
                  Cadastrar endereço
                </Link>
              </p>
            ) : (
              <fieldset className="mt-3 space-y-2">
                <legend className="sr-only">Escolha o endereço</legend>
                {resumo.enderecos.map((e) => (
                  <label
                    key={e.id}
                    aria-label={`${e.apelido ?? e.destinatario}: ${e.logradouro}, ${e.numero}, ${e.cidade}/${e.uf}`}
                    className={`flex cursor-pointer gap-3 rounded-lg border-2 p-3 ${enderecoMarcado === e.id ? "border-primaria-600 bg-primaria-50" : "border-slate-200"}`}
                  >
                    <input
                      type="radio"
                      name="endereco"
                      className="mt-1 accent-primaria-600"
                      checked={enderecoMarcado === e.id}
                      onChange={() => {
                        setEnderecoId(e.id);
                        setOpcaoFrete(null);
                      }}
                    />
                    <span>
                      <strong>{e.apelido ?? e.destinatario}</strong>
                      <span className="block text-sm text-slate-700">
                        {e.logradouro}, {e.numero} · {e.bairro} · {e.cidade}/{e.uf} · CEP{" "}
                        {formatarCep(e.cep)}
                      </span>
                    </span>
                  </label>
                ))}
                <Link
                  to="/minha-conta/enderecos"
                  className="inline-block text-sm font-semibold text-primaria-700 underline"
                >
                  Gerenciar endereços
                </Link>
              </fieldset>
            )}
          </section>

          <section aria-labelledby="titulo-entrega" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-entrega" className="text-lg font-semibold text-slate-900">
              2. Forma de entrega
            </h2>
            {resumo.opcoes_frete.length === 0 ? (
              <p className="mt-2 text-slate-700">
                Escolha um endereço para ver as opções de entrega.
              </p>
            ) : (
              <fieldset className="mt-3 space-y-2" aria-busy={carregando}>
                <legend className="sr-only">Escolha a forma de entrega</legend>
                {resumo.opcoes_frete.map((o) => (
                  <label
                    key={o.codigo}
                    className={`flex cursor-pointer items-center justify-between gap-3 rounded-lg border-2 p-3 ${freteMarcado === o.codigo ? "border-primaria-600 bg-primaria-50" : "border-slate-200"}`}
                  >
                    <span className="flex gap-3">
                      <input
                        type="radio"
                        name="frete"
                        className="accent-primaria-600"
                        checked={freteMarcado === o.codigo}
                        onChange={() => setOpcaoFrete(o.codigo)}
                      />
                      <span>
                        <strong>{o.servico}</strong>{" "}
                        <span className="text-slate-600">· {o.transportadora}</span>
                        <span className="block text-sm text-slate-700">
                          Até {prazoTexto(o.prazo_dias_uteis)}
                        </span>
                      </span>
                    </span>
                    <PrecoFrete opcao={o} />
                  </label>
                ))}
              </fieldset>
            )}
          </section>

          <section aria-labelledby="titulo-pagamento" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-pagamento" className="text-lg font-semibold text-slate-900">
              3. Forma de pagamento
            </h2>
            {resumo.formas_pagamento.length === 0 ? (
              <p className="mt-2 text-slate-700">
                Nenhuma forma de pagamento disponível no momento. Fale com a loja.
              </p>
            ) : (
              <fieldset className="mt-3 space-y-2" aria-busy={carregando}>
                <legend className="sr-only">Escolha a forma de pagamento</legend>
                {resumo.formas_pagamento.map((f) => (
                  <label
                    key={f.codigo}
                    className={`flex cursor-pointer gap-3 rounded-lg border-2 p-3 ${formaMarcada === f.codigo ? "border-primaria-600 bg-primaria-50" : "border-slate-200"}`}
                  >
                    <input
                      type="radio"
                      name="pagamento"
                      className="mt-1 accent-primaria-600"
                      checked={formaMarcada === f.codigo}
                      onChange={() => setFormaPagamento(f.codigo)}
                    />
                    <span>
                      <strong>{f.nome}</strong>{" "}
                      {f.percentual_desconto > 0 && (
                        <span className="ml-2 rounded-full bg-sucesso-100 px-2 py-0.5 text-sm font-semibold text-sucesso-700">
                          {f.percentual_desconto}% de desconto
                        </span>
                      )}
                      <span className="block text-sm text-slate-700">{f.descricao}</span>
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
          </section>

          <section aria-labelledby="titulo-revisao" className="rounded-xl bg-white p-5 shadow-sm">
            <h2 id="titulo-revisao" className="text-lg font-semibold text-slate-900">
              4. Revisão dos itens
            </h2>
            <ul className="mt-3 divide-y divide-slate-200">
              {carrinho.itens.map((i) => (
                <li key={i.produto_id} className="flex justify-between gap-3 py-2">
                  <span>
                    {i.quantidade} × {i.nome}
                    {i.aviso && (
                      <span className="block text-sm font-semibold text-perigo-700">{i.aviso}</span>
                    )}
                  </span>
                  <span className="font-semibold whitespace-nowrap">
                    {formatarMoeda(i.total_centavos)}
                  </span>
                </li>
              ))}
            </ul>
            <Link
              to="/carrinho"
              className="mt-2 inline-block text-sm font-semibold text-primaria-700 underline"
            >
              Alterar carrinho
            </Link>
          </section>
        </div>

        <aside
          aria-labelledby="titulo-total"
          className="h-fit space-y-4 rounded-xl bg-white p-5 shadow-sm"
        >
          <h2 id="titulo-total" className="text-lg font-semibold text-slate-900">
            Resumo do pedido
          </h2>
          <ResumoValores
            resumo={carrinho}
            frete={
              resumo.frete
                ? { rotulo: resumo.frete.servico, centavos: resumo.frete.preco_centavos }
                : null
            }
            total={resumo.total_centavos}
            descontoPagamento={resumo.desconto_pagamento_centavos}
          />
          {resumo.pendencias.length > 0 && (
            <Alerta tipo="aviso">
              <p className="font-semibold">Para continuar:</p>
              <ul className="mt-1 list-disc pl-5">
                {resumo.pendencias.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </Alerta>
          )}
          {erroFinalizar && (
            <Alerta tipo="erro" focar>
              {erroFinalizar}
            </Alerta>
          )}
          <Botao
            className="w-full"
            disabled={!resumo.pode_finalizar || carregando}
            carregando={finalizando}
            onClick={finalizar}
            aria-describedby="aviso-finalizar"
          >
            Finalizar pedido
          </Botao>
          <p id="aviso-finalizar" className="text-sm text-slate-600">
            {resumo.pode_finalizar
              ? "Os produtos ficam reservados para você até o prazo de pagamento."
              : "Resolva as pendências acima para finalizar."}
          </p>
        </aside>
      </div>
    </div>
  );
}
