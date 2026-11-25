import { useState } from "react";
import type { FormEvent } from "react";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { Campo } from "../../componentes/formulario/Campo";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { adminCatalogo } from "../../servicos/catalogo";
import type { Categoria, Marca } from "../../servicos/tiposCatalogo";
import { mensagemErro } from "../../utilitarios/erros";

type Mensagem = { tipo: "sucesso" | "erro"; texto: string } | null;

function SituacaoAtiva({ ativo }: { ativo: boolean }) {
  return ativo ? (
    <span className="rounded-full bg-sucesso-100 px-3 py-1 text-sm font-semibold text-sucesso-700">
      Ativa
    </span>
  ) : (
    <span className="rounded-full bg-slate-200 px-3 py-1 text-sm font-semibold text-slate-700">
      Inativa
    </span>
  );
}

/** Formulário de categoria (novo ou edição). */
function FormularioCategoria({
  inicial,
  aoSalvar,
  aoCancelar,
}: {
  inicial: Categoria | null;
  aoSalvar: (dados: Omit<Categoria, "id" | "slug">) => Promise<void>;
  aoCancelar: () => void;
}) {
  const [erro, setErro] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const enviar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const f = new FormData(evento.currentTarget);
    setSalvando(true);
    setErro(null);
    try {
      await aoSalvar({
        nome: String(f.get("nome") ?? "").trim(),
        descricao: String(f.get("descricao") ?? "").trim() || null,
        ordem: Number(f.get("ordem") || 0),
        eh_ativo: f.get("eh_ativo") === "on",
      });
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setSalvando(false);
    }
  };
  return (
    <form
      aria-label={inicial ? "Editar categoria" : "Nova categoria"}
      onSubmit={enviar}
      className="grid gap-4 rounded-xl bg-white p-5 shadow-sm md:grid-cols-6 md:items-end"
    >
      {erro && (
        <div className="md:col-span-6">
          <Alerta tipo="erro" focar>
            {erro}
          </Alerta>
        </div>
      )}
      <Campo
        rotulo="Nome"
        name="nome"
        obrigatorio
        minLength={2}
        maxLength={80}
        required
        defaultValue={inicial?.nome}
        className="md:col-span-2"
      />
      <Campo
        rotulo="Descrição"
        name="descricao"
        maxLength={500}
        defaultValue={inicial?.descricao ?? ""}
        className="md:col-span-3"
      />
      <Campo
        rotulo="Ordem"
        name="ordem"
        type="number"
        min={0}
        max={9999}
        defaultValue={inicial?.ordem ?? 0}
      />
      <div className="md:col-span-2">
        <CaixaSelecao name="eh_ativo" defaultChecked={inicial?.eh_ativo ?? true}>
          Ativa (aparece na loja)
        </CaixaSelecao>
      </div>
      <div className="flex gap-2 md:col-span-4 md:justify-end">
        <Botao type="submit" carregando={salvando}>
          Salvar
        </Botao>
        <Botao variante="fantasma" onClick={aoCancelar}>
          Cancelar
        </Botao>
      </div>
    </form>
  );
}

export function PaginaCategorias() {
  useTituloPagina("Categorias");
  const { dados, erro, carregando, recarregar } = useCarregar(adminCatalogo.categorias, []);
  const [editando, setEditando] = useState<Categoria | "nova" | null>(null);
  const [mensagem, setMensagem] = useState<Mensagem>(null);

  const salvar = async (valores: Omit<Categoria, "id" | "slug">) => {
    if (editando === "nova") await adminCatalogo.criarCategoria(valores);
    else if (editando) await adminCatalogo.atualizarCategoria(editando.id, valores);
    setEditando(null);
    setMensagem({ tipo: "sucesso", texto: "Categoria salva." });
    recarregar();
  };

  const remover = async (categoria: Categoria) => {
    try {
      await adminCatalogo.removerCategoria(categoria.id);
      setMensagem({ tipo: "sucesso", texto: `Categoria "${categoria.nome}" removida.` });
      recarregar();
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  return (
    <section aria-labelledby="titulo-categorias-admin" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1
          id="titulo-categorias-admin"
          className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
        >
          Categorias
        </h1>
        {!editando && <Botao onClick={() => setEditando("nova")}>Nova categoria</Botao>}
      </div>
      {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
      {editando && (
        <FormularioCategoria
          key={editando === "nova" ? "nova" : editando.id}
          inicial={editando === "nova" ? null : editando}
          aoSalvar={salvar}
          aoCancelar={() => setEditando(null)}
        />
      )}
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados && (
        <div className="overflow-x-auto rounded-xl bg-white shadow-sm">
          <table className="w-full text-left">
            <caption className="sr-only">Categorias cadastradas</caption>
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th scope="col" className="px-4 py-3">
                  Ordem
                </th>
                <th scope="col" className="px-4 py-3">
                  Nome
                </th>
                <th scope="col" className="px-4 py-3">
                  Situação
                </th>
                <th scope="col" className="px-4 py-3">
                  Ações
                </th>
              </tr>
            </thead>
            <tbody>
              {dados.map((c) => (
                <tr key={c.id} className="border-t border-slate-200">
                  <td className="px-4 py-3">{c.ordem}</td>
                  <td className="px-4 py-3 font-semibold">{c.nome}</td>
                  <td className="px-4 py-3">
                    <SituacaoAtiva ativo={c.eh_ativo} />
                  </td>
                  <td className="flex flex-wrap gap-2 px-4 py-3">
                    <Botao variante="fantasma" onClick={() => setEditando(c)}>
                      Editar <span className="sr-only">{c.nome}</span>
                    </Botao>
                    <Botao variante="fantasma" onClick={() => remover(c)}>
                      Remover <span className="sr-only">{c.nome}</span>
                    </Botao>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function PaginaMarcas() {
  useTituloPagina("Marcas");
  const { dados, erro, carregando, recarregar } = useCarregar(adminCatalogo.marcas, []);
  const [mensagem, setMensagem] = useState<Mensagem>(null);
  const [editando, setEditando] = useState<Marca | null>(null);

  const salvar = async (evento: FormEvent<HTMLFormElement>) => {
    evento.preventDefault();
    const formulario = evento.currentTarget;
    const f = new FormData(formulario);
    const valores = {
      nome: String(f.get("nome") ?? "").trim(),
      eh_ativo: f.get("eh_ativo") === "on",
    };
    try {
      if (editando) await adminCatalogo.atualizarMarca(editando.id, valores);
      else await adminCatalogo.criarMarca(valores);
      setMensagem({ tipo: "sucesso", texto: `Marca "${valores.nome}" salva.` });
      setEditando(null);
      formulario.reset();
      recarregar();
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  const remover = async (marca: Marca) => {
    try {
      await adminCatalogo.removerMarca(marca.id);
      setMensagem({ tipo: "sucesso", texto: `Marca "${marca.nome}" removida.` });
      recarregar();
    } catch (falha) {
      setMensagem({ tipo: "erro", texto: mensagemErro(falha) });
    }
  };

  return (
    <section aria-labelledby="titulo-marcas" className="space-y-4">
      <h1
        id="titulo-marcas"
        className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]"
      >
        Marcas
      </h1>
      {mensagem && <Alerta tipo={mensagem.tipo}>{mensagem.texto}</Alerta>}
      <form
        key={editando?.id ?? "nova"}
        aria-label={editando ? "Editar marca" : "Nova marca"}
        onSubmit={salvar}
        className="flex flex-col gap-4 rounded-xl bg-white p-5 shadow-sm md:flex-row md:items-end"
      >
        <Campo
          rotulo={editando ? "Nome da marca" : "Nova marca"}
          name="nome"
          obrigatorio
          required
          minLength={2}
          maxLength={80}
          defaultValue={editando?.nome}
          className="flex-1"
        />
        <CaixaSelecao name="eh_ativo" defaultChecked={editando?.eh_ativo ?? true}>
          Ativa
        </CaixaSelecao>
        <Botao type="submit">{editando ? "Salvar marca" : "Adicionar marca"}</Botao>
        {editando && (
          <Botao variante="fantasma" onClick={() => setEditando(null)}>
            Cancelar
          </Botao>
        )}
      </form>
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {dados && (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {dados.map((m) => (
            <li
              key={m.id}
              className="flex items-center justify-between gap-2 rounded-xl bg-white p-5 shadow-sm"
            >
              <span className="font-semibold">{m.nome}</span>
              <span className="flex items-center gap-2">
                <SituacaoAtiva ativo={m.eh_ativo} />
                <button
                  type="button"
                  className="font-semibold text-primaria-700 underline"
                  onClick={() => setEditando(m)}
                >
                  Editar <span className="sr-only">{m.nome}</span>
                </button>
                <button
                  type="button"
                  className="font-semibold text-perigo-700 underline"
                  onClick={() => remover(m)}
                >
                  Remover <span className="sr-only">{m.nome}</span>
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
