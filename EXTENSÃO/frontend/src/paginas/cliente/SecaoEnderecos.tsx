import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { ErroApi } from "../../servicos/api";
import { buscarCep, minhaConta } from "../../servicos/minhaConta";
import type { Endereco, EnderecoEntrada } from "../../servicos/tipos";
import { aplicarErrosApi, mensagemErro } from "../../utilitarios/erros";
import { formatarCep } from "../../utilitarios/formatacao";
import { mascararCep } from "../../utilitarios/mascaras";

const UFS = [
  "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
  "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
]; // prettier-ignore

const esquema = z.object({
  apelido: z.string().max(40, "Máximo de 40 caracteres."),
  destinatario: z.string().trim().min(3, "Informe quem vai receber."),
  cep: z.string().refine((v) => v.replace(/\D/g, "").length === 8, "CEP deve ter 8 dígitos."),
  logradouro: z.string().trim().min(2, "Informe a rua/avenida."),
  numero: z.string().trim().min(1, "Informe o número (ou S/N)."),
  complemento: z.string().max(100, "Máximo de 100 caracteres."),
  bairro: z.string().trim().min(1, "Informe o bairro."),
  cidade: z.string().trim().min(1, "Informe a cidade."),
  uf: z.string().refine((v) => UFS.includes(v), "Selecione a UF."),
  codigo_ibge: z.string(),
});
type Dados = z.infer<typeof esquema>;
const CAMPOS = Object.keys(esquema.shape);

const VAZIO: Dados = {
  apelido: "", destinatario: "", cep: "", logradouro: "", numero: "", complemento: "",
  bairro: "", cidade: "", uf: "", codigo_ibge: "",
}; // prettier-ignore

function paraEntrada(dados: Dados): EnderecoEntrada {
  return {
    ...dados,
    apelido: dados.apelido || null,
    complemento: dados.complemento || null,
    codigo_ibge: dados.codigo_ibge || null,
  };
}

function FormularioEndereco({
  inicial,
  aoSalvar,
  aoCancelar,
}: {
  inicial: Endereco | null;
  aoSalvar: (dados: EnderecoEntrada) => Promise<void>;
  aoCancelar: () => void;
}) {
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const [avisoCep, setAvisoCep] = useState<string | null>(null);
  const [buscandoCep, setBuscandoCep] = useState(false);
  const {
    register,
    handleSubmit,
    setValue,
    setError,
    setFocus,
    formState: { errors, isSubmitting },
  } = useForm<Dados>({
    resolver: zodResolver(esquema),
    defaultValues: inicial
      ? {
          ...inicial,
          cep: formatarCep(inicial.cep),
          apelido: inicial.apelido ?? "",
          complemento: inicial.complemento ?? "",
          codigo_ibge: inicial.codigo_ibge ?? "",
        }
      : VAZIO,
  });

  /** RF-CLI-05: preenche o endereço automaticamente ao completar o CEP. */
  const aoDigitarCep = async (evento: React.ChangeEvent<HTMLInputElement>) => {
    const cep = mascararCep(evento.target.value);
    setValue("cep", cep);
    setAvisoCep(null);
    if (cep.replace(/\D/g, "").length !== 8) return;
    setBuscandoCep(true);
    try {
      const encontrado = await buscarCep(cep);
      const opcoes = { shouldValidate: true };
      setValue("logradouro", encontrado.logradouro, opcoes);
      setValue("bairro", encontrado.bairro, opcoes);
      setValue("cidade", encontrado.cidade, opcoes);
      setValue("uf", encontrado.uf, opcoes);
      setValue("codigo_ibge", encontrado.codigo_ibge ?? "");
      setAvisoCep("Endereço encontrado. Confira e informe o número.");
      setFocus("numero");
    } catch (erro) {
      setAvisoCep(
        erro instanceof ErroApi && erro.status === 404
          ? "CEP não encontrado. Preencha o endereço manualmente."
          : mensagemErro(erro),
      );
    } finally {
      setBuscandoCep(false);
    }
  };

  const enviar = async (dados: Dados) => {
    setErroGeral(null);
    try {
      await aoSalvar(paraEntrada(dados));
    } catch (erro) {
      setErroGeral(aplicarErrosApi(erro, setError, CAMPOS));
    }
  };

  return (
    <form
      noValidate
      onSubmit={handleSubmit(enviar)}
      aria-label={inicial ? "Editar endereço" : "Novo endereço"}
      className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
    >
      <h3 className="text-base font-semibold text-slate-900">
        {inicial ? "Editar endereço" : "Novo endereço"}
      </h3>
      {erroGeral && (
        <Alerta tipo="erro" focar>
          {erroGeral}
        </Alerta>
      )}
      <div className="grid gap-4 sm:grid-cols-6">
        <Campo
          rotulo="CEP"
          obrigatorio
          inputMode="numeric"
          autoComplete="postal-code"
          className="sm:col-span-2"
          dica={
            buscandoCep
              ? "Buscando endereço…"
              : (avisoCep ?? "O endereço é preenchido automaticamente.")
          }
          erro={errors.cep?.message}
          {...register("cep", { onChange: aoDigitarCep })}
        />
        <Campo
          rotulo="Apelido"
          placeholder="Ex.: Fábrica, Escritório"
          className="sm:col-span-4"
          erro={errors.apelido?.message}
          {...register("apelido")}
        />
        <Campo
          rotulo="Rua / avenida"
          obrigatorio
          autoComplete="address-line1"
          className="sm:col-span-4"
          erro={errors.logradouro?.message}
          {...register("logradouro")}
        />
        <Campo
          rotulo="Número"
          obrigatorio
          className="sm:col-span-2"
          erro={errors.numero?.message}
          {...register("numero")}
        />
        <Campo
          rotulo="Complemento"
          autoComplete="address-line2"
          className="sm:col-span-3"
          erro={errors.complemento?.message}
          {...register("complemento")}
        />
        <Campo
          rotulo="Bairro"
          obrigatorio
          className="sm:col-span-3"
          erro={errors.bairro?.message}
          {...register("bairro")}
        />
        <Campo
          rotulo="Cidade"
          obrigatorio
          autoComplete="address-level2"
          className="sm:col-span-4"
          erro={errors.cidade?.message}
          {...register("cidade")}
        />
        <CampoSelecao
          rotulo="UF"
          obrigatorio
          className="sm:col-span-2"
          opcoes={[
            { valor: "", texto: "Selecione" },
            ...UFS.map((uf) => ({ valor: uf, texto: uf })),
          ]}
          erro={errors.uf?.message}
          {...register("uf")}
        />
        <Campo
          rotulo="Destinatário"
          obrigatorio
          autoComplete="name"
          className="sm:col-span-6"
          erro={errors.destinatario?.message}
          {...register("destinatario")}
        />
      </div>
      <div className="flex flex-wrap gap-3">
        <Botao type="submit" carregando={isSubmitting}>
          Salvar endereço
        </Botao>
        <Botao variante="fantasma" onClick={aoCancelar}>
          Cancelar
        </Botao>
      </div>
    </form>
  );
}

function CartaoEndereco({
  endereco,
  aoEditar,
  aoAtualizar,
}: {
  endereco: Endereco;
  aoEditar: () => void;
  aoAtualizar: (mensagem: string) => void;
}) {
  const [confirmandoRemocao, setConfirmandoRemocao] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const titulo = endereco.apelido || `${endereco.logradouro}, ${endereco.numero}`;

  const executar = async (acao: () => Promise<unknown>, mensagem: string) => {
    setOcupado(true);
    setErro(null);
    try {
      await acao();
      aoAtualizar(mensagem);
    } catch (falha) {
      setErro(mensagemErro(falha));
      setOcupado(false);
    }
  };

  return (
    <li className="rounded-xl bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-bold text-primaria-900">{titulo}</h3>
        {endereco.eh_principal && (
          <span className="rounded-full bg-sucesso-100 px-3 py-1 text-sm font-semibold text-sucesso-700">
            Principal
          </span>
        )}
      </div>
      <address className="mt-2 text-slate-700 not-italic">
        {endereco.logradouro}, {endereco.numero}
        {endereco.complemento ? ` — ${endereco.complemento}` : ""}
        <br />
        {endereco.bairro} · {endereco.cidade}/{endereco.uf} · CEP {formatarCep(endereco.cep)}
        <br />
        Destinatário: {endereco.destinatario}
      </address>
      {erro && (
        <div className="mt-2">
          <Alerta tipo="erro">{erro}</Alerta>
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <Botao variante="fantasma" onClick={aoEditar} disabled={ocupado}>
          Editar <span className="sr-only">{titulo}</span>
        </Botao>
        {!endereco.eh_principal && (
          <Botao
            variante="fantasma"
            disabled={ocupado}
            onClick={() =>
              executar(
                () => minhaConta.definirPrincipal(endereco.id),
                "Endereço principal alterado.",
              )
            }
          >
            Tornar principal <span className="sr-only">{titulo}</span>
          </Botao>
        )}
        {confirmandoRemocao ? (
          <>
            <Botao
              variante="perigo"
              carregando={ocupado}
              onClick={() =>
                executar(() => minhaConta.removerEndereco(endereco.id), "Endereço removido.")
              }
            >
              Confirmar remoção
            </Botao>
            <Botao variante="fantasma" onClick={() => setConfirmandoRemocao(false)}>
              Manter endereço
            </Botao>
          </>
        ) : (
          <Botao variante="fantasma" disabled={ocupado} onClick={() => setConfirmandoRemocao(true)}>
            Remover <span className="sr-only">{titulo}</span>
          </Botao>
        )}
      </div>
    </li>
  );
}

export function SecaoEnderecos() {
  useTituloPagina("Meus endereços");
  const {
    dados: enderecos,
    erro,
    carregando,
    recarregar,
  } = useCarregar(minhaConta.listarEnderecos, []);
  const [editando, setEditando] = useState<Endereco | "novo" | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const concluir = (texto: string) => {
    setEditando(null);
    setMensagem(texto);
    recarregar();
  };

  const salvar = async (dados: EnderecoEntrada) => {
    if (editando === "novo") {
      await minhaConta.criarEndereco(dados);
      concluir("Endereço cadastrado.");
    } else if (editando) {
      await minhaConta.atualizarEndereco(editando.id, dados);
      concluir("Endereço atualizado.");
    }
  };

  return (
    <section aria-labelledby="titulo-enderecos" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="titulo-enderecos" className="text-lg font-semibold text-slate-900">
          Endereços de entrega
        </h2>
        {!editando && (
          <Botao
            onClick={() => {
              setMensagem(null);
              setEditando("novo");
            }}
          >
            Novo endereço
          </Botao>
        )}
      </div>
      {mensagem && <Alerta tipo="sucesso">{mensagem}</Alerta>}
      {editando && (
        <FormularioEndereco
          key={editando === "novo" ? "novo" : editando.id}
          inicial={editando === "novo" ? null : editando}
          aoSalvar={salvar}
          aoCancelar={() => setEditando(null)}
        />
      )}
      {carregando && <Carregando />}
      {erro && <Alerta tipo="erro">{erro}</Alerta>}
      {enderecos && enderecos.length === 0 && !editando && (
        <p className="rounded-xl bg-white p-6 text-slate-700 shadow-sm">
          Você ainda não cadastrou endereços.
        </p>
      )}
      {enderecos && enderecos.length > 0 && (
        <ul className="grid gap-4 md:grid-cols-2">
          {enderecos.map((endereco) => (
            <CartaoEndereco
              key={endereco.id}
              endereco={endereco}
              aoEditar={() => {
                setMensagem(null);
                setEditando(endereco);
              }}
              aoAtualizar={concluir}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
