import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";

import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminCatalogo } from "../../servicos/catalogo";
import { financeiroApi, hojeIso } from "../../servicos/financeiro";
import { NOMES_MOVIMENTACAO } from "../../servicos/tiposCatalogo";
import type { ProdutoAdmin, ProdutoEntrada, TipoMovimentacao } from "../../servicos/tiposCatalogo";
import { reaisParaCentavos } from "../../utilitarios/dinheiro";
import { mensagemErro } from "../../utilitarios/erros";
import { formatarDataHora } from "../../utilitarios/formatacao";
import { FaixasDescontoProduto } from "./FaixasDescontoProduto";
import { FormularioProduto } from "./FormularioProduto";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

// -------------------------------------------------------------------------------------- fotos

function GerenciarImagens({
  produto,
  aoAtualizar,
}: {
  produto: ProdutoAdmin;
  aoAtualizar: (p: ProdutoAdmin) => void;
}) {
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [enviando, setEnviando] = useState(false);

  const executar = async (acao: () => Promise<ProdutoAdmin>, texto: string) => {
    setMensagem(null);
    try {
      aoAtualizar(await acao());
      setMensagem({ tipo: "sucesso", texto });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const dados = new FormData(formulario);
    const arquivo = dados.get("arquivo");
    const alt = String(dados.get("texto_alternativo") ?? "").trim();
    if (!(arquivo instanceof File) || arquivo.size === 0) {
      setMensagem({ tipo: "erro", texto: "Selecione uma foto." });
      return;
    }
    if (alt.length < 3) {
      setMensagem({
        tipo: "erro",
        texto: "Descreva a foto (texto alternativo, para leitores de tela).",
      });
      return;
    }
    setEnviando(true);
    await executar(() => adminCatalogo.enviarImagem(produto.id, arquivo, alt), "Foto enviada.");
    setEnviando(false);
    formulario.reset();
  };

  return (
    <section aria-labelledby="titulo-fotos" className="rounded-xl bg-white p-5 shadow-sm">
      <h2 id="titulo-fotos" className="text-lg font-semibold text-slate-900">
        Fotos
      </h2>
      {mensagem && (
        <div className="mt-3">
          <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>
        </div>
      )}
      {produto.imagens.length > 0 ? (
        <ul className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
          {produto.imagens.map((imagem) => (
            <li key={imagem.id} className="rounded-lg border border-slate-200 p-2">
              <img
                src={imagem.url}
                alt={imagem.texto_alternativo}
                className="aspect-square w-full object-contain"
              />
              <p className="mt-1 text-sm text-slate-700">{imagem.texto_alternativo}</p>
              {imagem.eh_principal ? (
                <p className="text-sm font-semibold text-sucesso-700">Foto principal</p>
              ) : (
                <button
                  type="button"
                  className="text-sm font-semibold text-primaria-700 underline"
                  onClick={() =>
                    executar(
                      () => adminCatalogo.imagemPrincipal(produto.id, imagem.id),
                      "Foto principal alterada.",
                    )
                  }
                >
                  Tornar principal <span className="sr-only">{imagem.texto_alternativo}</span>
                </button>
              )}
              <button
                type="button"
                className="ml-2 text-sm font-semibold text-perigo-700 underline"
                onClick={() =>
                  executar(
                    () => adminCatalogo.removerImagem(produto.id, imagem.id),
                    "Foto removida.",
                  )
                }
              >
                Remover <span className="sr-only">foto {imagem.texto_alternativo}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-slate-700">Nenhuma foto cadastrada.</p>
      )}
      <form
        aria-label="Enviar foto"
        onSubmit={enviar}
        className="mt-4 grid gap-4 md:grid-cols-3 md:items-end"
      >
        <Campo
          rotulo="Arquivo (JPG, PNG ou WebP, até 5 MB)"
          name="arquivo"
          type="file"
          accept="image/jpeg,image/png,image/webp"
        />
        <Campo
          rotulo="Descrição da foto"
          name="texto_alternativo"
          dica="Lida pelos leitores de tela."
          maxLength={200}
        />
        <Botao type="submit" carregando={enviando}>
          Enviar foto
        </Botao>
      </form>
    </section>
  );
}

// ------------------------------------------------------------------------------------- estoque

const TIPOS_MANUAIS: TipoMovimentacao[] = [
  "ENTRADA",
  "AJUSTE_POSITIVO",
  "AJUSTE_NEGATIVO",
  "PERDA",
];

function EstoqueProduto({
  produto,
  aoMovimentar,
}: {
  produto: ProdutoAdmin;
  aoMovimentar: () => void;
}) {
  const historico = useCarregar(
    (s) => adminCatalogo.movimentacoes({ produto_id: produto.id, tamanho: 10 }, s),
    [produto.id, produto.estoque_fisico],
  );
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [tipo, setTipo] = useState<TipoMovimentacao>("ENTRADA");
  const [enviando, setEnviando] = useState(false);
  const [gerarConta, setGerarConta] = useState(false);
  const fornecedores = useCarregar((s) => financeiroApi.fornecedores(s), []);

  const registrar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const f = new FormData(formulario);
    const custo = String(f.get("custo") ?? "").trim();
    const contaPagar = tipo === "ENTRADA" && gerarConta;
    if (contaPagar && !custo) {
      setMensagem({ tipo: "erro", texto: "Informe o custo unitário para gerar a conta a pagar." });
      return;
    }
    setEnviando(true);
    setMensagem(null);
    try {
      const mov = await adminCatalogo.movimentar({
        produto_id: produto.id,
        tipo,
        quantidade: Number(f.get("quantidade")),
        motivo: String(f.get("motivo") ?? "").trim() || null,
        custo_unitario_centavos: custo ? reaisParaCentavos(custo) : null,
        documento_referencia: String(f.get("documento") ?? "").trim() || null,
        gerar_conta_pagar: contaPagar,
        fornecedor_id: contaPagar && f.get("fornecedor") ? Number(f.get("fornecedor")) : null,
        vencimento_em: contaPagar ? String(f.get("vencimento") ?? "") || null : null,
      });
      setMensagem({
        tipo: "sucesso",
        texto: `${NOMES_MOVIMENTACAO[mov.tipo]} registrada. Estoque físico: ${mov.fisico_depois}.`,
      });
      formulario.reset();
      setGerarConta(false);
      aoMovimentar();
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    } finally {
      setEnviando(false);
    }
  };

  const exigeMotivo = tipo !== "ENTRADA";
  return (
    <section aria-labelledby="titulo-estoque-produto" className="rounded-xl bg-white p-5 shadow-sm">
      <h2 id="titulo-estoque-produto" className="text-lg font-semibold text-slate-900">
        Estoque
      </h2>
      <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ["Físico", produto.estoque_fisico],
          ["Reservado (pedidos)", produto.estoque_reservado],
          ["Disponível para venda", produto.estoque_disponivel],
          ["Mínimo", produto.estoque_minimo],
        ].map(([rotulo, valor]) => (
          <div key={rotulo} className="rounded-lg bg-slate-50 p-3">
            <dt className="text-sm text-slate-600">{rotulo}</dt>
            <dd className="text-xl font-semibold tracking-tight text-slate-900">{valor}</dd>
          </div>
        ))}
      </dl>
      {produto.abaixo_do_minimo && (
        <p className="mt-2 font-semibold text-perigo-700">Estoque abaixo do mínimo.</p>
      )}
      {mensagem && (
        <div className="mt-3">
          <Alerta tipo={mensagem.tipo} focar={mensagem.tipo === "erro"}>
            {mensagem.texto}
          </Alerta>
        </div>
      )}

      <form
        aria-label="Registrar movimentação"
        onSubmit={registrar}
        className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:items-end"
      >
        <CampoSelecao
          rotulo="Tipo"
          value={tipo}
          onChange={(e) => setTipo(e.target.value as TipoMovimentacao)}
          opcoes={TIPOS_MANUAIS.map((t) => ({ valor: t, texto: NOMES_MOVIMENTACAO[t] }))}
        />
        <Campo rotulo="Quantidade" name="quantidade" type="number" min={1} required obrigatorio />
        {tipo === "ENTRADA" ? (
          <>
            <Campo rotulo="Custo unitário (R$)" name="custo" inputMode="decimal" />
            <Campo rotulo="Documento (NF)" name="documento" maxLength={60} />
            <div className="sm:col-span-2 lg:col-span-5">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={gerarConta}
                  onChange={(e) => setGerarConta(e.target.checked)}
                />
                Gerar conta a pagar ao fornecedor (quantidade × custo)
              </label>
              <p className="text-sm text-slate-600">
                O preço de custo do produto é atualizado pelo custo médio ponderado.
              </p>
            </div>
            {gerarConta && (
              <>
                <CampoSelecao
                  rotulo="Fornecedor"
                  name="fornecedor"
                  opcoes={[
                    { valor: "", texto: "Não informado" },
                    ...(fornecedores.dados ?? [])
                      .filter((x) => x.eh_ativo)
                      .map((x) => ({ valor: String(x.id), texto: x.razao_social })),
                  ]}
                />
                <Campo
                  rotulo="Vencimento"
                  name="vencimento"
                  type="date"
                  required
                  obrigatorio
                  defaultValue={hojeIso(30)}
                />
              </>
            )}
          </>
        ) : (
          <Campo
            rotulo="Motivo"
            name="motivo"
            required={exigeMotivo}
            obrigatorio={exigeMotivo}
            maxLength={255}
            className="lg:col-span-2"
          />
        )}
        <Botao type="submit" carregando={enviando}>
          Registrar
        </Botao>
      </form>

      <h3 className="mt-6 font-bold text-primaria-900">Últimas movimentações</h3>
      {historico.dados && historico.dados.itens.length > 0 ? (
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="sr-only">Últimas movimentações do produto</caption>
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th scope="col" className="px-3 py-2">
                  Data
                </th>
                <th scope="col" className="px-3 py-2">
                  Tipo
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Qtd.
                </th>
                <th scope="col" className="px-3 py-2 text-right">
                  Físico
                </th>
                <th scope="col" className="px-3 py-2">
                  Motivo / documento
                </th>
              </tr>
            </thead>
            <tbody>
              {historico.dados.itens.map((m) => (
                <tr key={m.id} className="border-t border-slate-200">
                  <td className="px-3 py-2 whitespace-nowrap">{formatarDataHora(m.criado_em)}</td>
                  <td className="px-3 py-2">{NOMES_MOVIMENTACAO[m.tipo]}</td>
                  <td className="px-3 py-2 text-right">{m.quantidade}</td>
                  <td className="px-3 py-2 text-right whitespace-nowrap">
                    {m.fisico_antes} → {m.fisico_depois}
                  </td>
                  <td className="px-3 py-2">{m.motivo ?? m.documento_referencia ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mt-2 text-slate-700">Nenhuma movimentação ainda.</p>
      )}
    </section>
  );
}

// -------------------------------------------------------------------------------------- página

export function PaginaProdutoEdicao() {
  const { id } = useParams();
  const ehNovo = id === "novo";
  const produtoId = Number(id);
  const navegar = useNavigate();
  const local = useLocation();
  const categorias = useCarregar(adminCatalogo.categorias, []);
  const marcas = useCarregar(adminCatalogo.marcas, []);
  const produto = useCarregar<ProdutoAdmin | null>(
    (s) => (ehNovo ? Promise.resolve(null) : adminCatalogo.produto(produtoId, s)),
    [id],
  );
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  // Vindo de "Novo produto", a mesma tela é reaproveitada: a mensagem reage à navegação.
  const recemCriado = (local.state as { criado?: boolean } | null)?.criado ?? false;
  useEffect(() => {
    setMensagem(
      recemCriado
        ? {
            tipo: "sucesso",
            texto: "Produto cadastrado! Agora adicione fotos e registre a entrada de estoque.",
          }
        : null,
    );
  }, [recemCriado, local.key]);
  const [confirmandoExclusao, setConfirmandoExclusao] = useState(false);
  useTituloPagina(ehNovo ? "Novo produto" : (produto.dados?.nome ?? "Produto"));

  if (categorias.carregando || marcas.carregando || produto.carregando) return <Carregando />;
  const erro = categorias.erro ?? marcas.erro ?? produto.erro;
  if (erro) return <Alerta tipo="erro">{erro}</Alerta>;

  const salvar = async (dados: ProdutoEntrada) => {
    if (ehNovo) {
      const criado = await adminCatalogo.criarProduto(dados);
      navegar(`/admin/produtos/${criado.id}`, { replace: true, state: { criado: true } });
    } else {
      produto.definirDados(await adminCatalogo.atualizarProduto(produtoId, dados));
      setMensagem({ tipo: "sucesso", texto: "Alterações salvas." });
      window.scrollTo({ top: 0 });
    }
  };

  const executar = async (acao: () => Promise<ProdutoAdmin>, texto: string) => {
    try {
      produto.definirDados(await acao());
      setMensagem({ tipo: "sucesso", texto });
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  const excluir = async () => {
    try {
      await adminCatalogo.removerProduto(produtoId);
      navegar("/admin/produtos", { replace: true });
    } catch (falha) {
      setConfirmandoExclusao(false);
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  const atual = produto.dados;
  return (
    <div className="space-y-6">
      <Link to="/admin/produtos" className="font-semibold text-primaria-600 underline">
        ← Voltar para produtos
      </Link>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
          {atual ? atual.nome : "Novo produto"}
        </h1>
        {atual && (
          <div className="flex flex-wrap gap-2">
            {atual.eh_ativo && (
              <Link
                to={`/produto/${atual.slug}`}
                className="rounded-lg border border-primaria-600 px-4 py-2 font-semibold text-primaria-700"
              >
                Ver na loja
              </Link>
            )}
            {atual.eh_ativo ? (
              <Botao
                variante="fantasma"
                onClick={() =>
                  executar(() => adminCatalogo.inativar(atual.id), "Produto retirado da loja.")
                }
              >
                Inativar
              </Botao>
            ) : (
              <Botao
                variante="secundario"
                onClick={() =>
                  executar(() => adminCatalogo.ativar(atual.id), "Produto ativado na loja.")
                }
              >
                Ativar
              </Botao>
            )}
            {confirmandoExclusao ? (
              <>
                <Botao variante="perigo" onClick={excluir}>
                  Confirmar exclusão
                </Botao>
                <Botao variante="fantasma" onClick={() => setConfirmandoExclusao(false)}>
                  Cancelar
                </Botao>
              </>
            ) : (
              <Botao variante="fantasma" onClick={() => setConfirmandoExclusao(true)}>
                Excluir
              </Botao>
            )}
          </div>
        )}
      </div>
      {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
      {atual && (
        <>
          <GerenciarImagens produto={atual} aoAtualizar={produto.definirDados} />
          <FaixasDescontoProduto produtoId={atual.id} />
          <EstoqueProduto
            produto={atual}
            // Atualiza só os dados (sem "carregando"), para não apagar a mensagem da seção.
            aoMovimentar={async () => produto.definirDados(await adminCatalogo.produto(atual.id))}
          />
        </>
      )}
      <FormularioProduto
        key={atual?.atualizado_em ?? "novo"}
        produto={atual}
        categorias={categorias.dados ?? []}
        marcas={marcas.dados ?? []}
        aoSalvar={salvar}
      />
    </div>
  );
}
