import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useParams } from "react-router";

import { Campo } from "../../componentes/formulario/Campo";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { admin } from "../../servicos/admin";
import type { ClienteDetalhe } from "../../servicos/tipos";
import { mensagemErro } from "../../utilitarios/erros";
import {
  formatarCep,
  formatarCnpj,
  formatarCpf,
  formatarData,
  formatarDataHora,
  formatarTelefone,
} from "../../utilitarios/formatacao";
import { Situacao } from "./PaginaClientes";

function Item({ rotulo, valor }: { rotulo: string; valor: string | null | undefined }) {
  return (
    <div>
      <dt className="text-sm text-slate-600">{rotulo}</dt>
      <dd className="font-semibold break-words">{valor || "—"}</dd>
    </div>
  );
}

function AcoesBloqueio({
  cliente,
  aoAtualizar,
}: {
  cliente: ClienteDetalhe;
  aoAtualizar: (cliente: ClienteDetalhe, mensagem: string) => void;
}) {
  const [motivo, setMotivo] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const executar = async (acao: () => Promise<ClienteDetalhe>, mensagem: string) => {
    setOcupado(true);
    setErro(null);
    try {
      aoAtualizar(await acao(), mensagem);
      setMotivo("");
    } catch (falha) {
      setErro(mensagemErro(falha));
    } finally {
      setOcupado(false);
    }
  };

  const bloquear = (evento: FormEvent) => {
    evento.preventDefault();
    if (motivo.trim().length < 5) {
      setErro("Informe o motivo do bloqueio (mínimo de 5 caracteres).");
      return;
    }
    void executar(() => admin.bloquearCliente(cliente.id, motivo.trim()), "Cliente bloqueado.");
  };

  const bloqueadoPorTentativas =
    cliente.bloqueado_ate !== null && new Date(cliente.bloqueado_ate) > new Date();

  return (
    <section aria-labelledby="titulo-acoes" className="rounded-xl bg-white p-6 shadow-sm">
      <h2 id="titulo-acoes" className="text-lg font-semibold text-slate-900">
        Acesso
      </h2>
      {erro && (
        <div className="mt-3">
          <Alerta tipo="erro">{erro}</Alerta>
        </div>
      )}
      {cliente.eh_bloqueado || bloqueadoPorTentativas ? (
        <div className="mt-3 space-y-3">
          <p className="text-slate-700">
            {cliente.eh_bloqueado
              ? `Bloqueado pelo administrador. Motivo: ${cliente.motivo_bloqueio ?? "—"}`
              : `Bloqueado temporariamente por tentativas de login até ${formatarDataHora(cliente.bloqueado_ate)}.`}
          </p>
          <Botao
            variante="secundario"
            carregando={ocupado}
            onClick={() =>
              executar(() => admin.desbloquearCliente(cliente.id), "Cliente desbloqueado.")
            }
          >
            Desbloquear cliente
          </Botao>
        </div>
      ) : (
        <form noValidate onSubmit={bloquear} className="mt-3 max-w-lg space-y-3">
          <p className="text-slate-700">
            O cliente bloqueado não consegue entrar nem comprar, e as sessões abertas são encerradas
            na hora.
          </p>
          <Campo
            rotulo="Motivo do bloqueio"
            obrigatorio
            value={motivo}
            maxLength={255}
            onChange={(e) => setMotivo(e.target.value)}
          />
          <Botao type="submit" variante="perigo" carregando={ocupado}>
            Bloquear cliente
          </Botao>
        </form>
      )}
    </section>
  );
}

export function PaginaClienteDetalhe() {
  const { id } = useParams();
  const clienteId = Number(id);
  const {
    dados: cliente,
    erro,
    carregando,
    definirDados,
  } = useCarregar((signal) => admin.obterCliente(clienteId, signal), [clienteId]);
  const [mensagem, setMensagem] = useState<string | null>(null);
  useTituloPagina(cliente ? (cliente.razao_social ?? cliente.nome) : "Cliente");

  if (carregando) return <Carregando />;
  if (erro || !cliente) {
    return (
      <div className="space-y-4">
        <Alerta tipo="erro">{erro}</Alerta>
        <Link to="/admin/clientes" className="font-semibold text-primaria-600 underline">
          Voltar para clientes
        </Link>
      </div>
    );
  }

  const ehPj = cliente.tipo_pessoa === "PJ";
  return (
    <div className="space-y-6">
      <Link to="/admin/clientes" className="font-semibold text-primaria-600 underline">
        ← Voltar para clientes
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
          {cliente.razao_social ?? cliente.nome}
        </h1>
        <Situacao bloqueado={cliente.eh_bloqueado} />
      </div>
      {mensagem && <Alerta tipo="sucesso">{mensagem}</Alerta>}

      <section aria-labelledby="titulo-cadastro" className="rounded-xl bg-white p-6 shadow-sm">
        <h2 id="titulo-cadastro" className="text-lg font-semibold text-slate-900">
          Cadastro
        </h2>
        <dl className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Item rotulo="Tipo" valor={ehPj ? "Pessoa jurídica" : "Pessoa física"} />
          {ehPj ? (
            <>
              <Item rotulo="CNPJ" valor={formatarCnpj(cliente.cnpj ?? "")} />
              <Item rotulo="Inscrição estadual" valor={cliente.inscricao_estadual} />
              <Item rotulo="Nome fantasia" valor={cliente.nome_fantasia} />
              <Item rotulo="Responsável" valor={cliente.nome} />
            </>
          ) : (
            <>
              <Item rotulo="CPF" valor={formatarCpf(cliente.cpf ?? "")} />
              <Item rotulo="Data de nascimento" valor={formatarData(cliente.data_nascimento)} />
            </>
          )}
          <Item rotulo="E-mail" valor={cliente.email} />
          <Item
            rotulo="E-mail confirmado"
            valor={
              cliente.email_confirmado_em ? formatarDataHora(cliente.email_confirmado_em) : "Não"
            }
          />
          <Item rotulo="Telefone" valor={formatarTelefone(cliente.telefone)} />
          <Item rotulo="Cliente desde" valor={formatarDataHora(cliente.criado_em)} />
          <Item rotulo="Último acesso" valor={formatarDataHora(cliente.ultimo_login_em)} />
          <Item
            rotulo="Tentativas de login com erro"
            valor={String(cliente.tentativas_login_falhas)}
          />
        </dl>
      </section>

      <AcoesBloqueio
        cliente={cliente}
        aoAtualizar={(atualizado, texto) => {
          definirDados(atualizado);
          setMensagem(texto);
        }}
      />

      <section
        aria-labelledby="titulo-enderecos-cliente"
        className="rounded-xl bg-white p-6 shadow-sm"
      >
        <h2 id="titulo-enderecos-cliente" className="text-lg font-semibold text-slate-900">
          Endereços
        </h2>
        {cliente.enderecos.length === 0 ? (
          <p className="mt-3 text-slate-700">Nenhum endereço cadastrado.</p>
        ) : (
          <ul className="mt-3 space-y-3">
            {cliente.enderecos.map((e) => (
              <li key={e.id} className="border-l-4 border-primaria-100 pl-3 text-slate-800">
                {e.logradouro}, {e.numero}
                {e.complemento ? ` — ${e.complemento}` : ""} · {e.bairro} · {e.cidade}/{e.uf} · CEP{" "}
                {formatarCep(e.cep)}
                {e.eh_principal && <strong> (principal)</strong>}
              </li>
            ))}
          </ul>
        )}
      </section>
      <p className="text-sm text-slate-600">O histórico de pedidos do cliente chega na Etapa 5.</p>
    </div>
  );
}
