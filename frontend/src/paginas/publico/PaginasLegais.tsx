import type { ReactNode } from "react";
import { Link } from "react-router";

import { Carregando } from "../../componentes/ui/Carregando";
import { useCarregar } from "../../hooks/useCarregar";
import { useTituloPagina } from "../../hooks/useTituloPagina";
import { posVendaApi } from "../../servicos/posvenda";
import { formatarCep, formatarCnpj, formatarTelefone } from "../../utilitarios/formatacao";

/**
 * RASCUNHOS dos documentos legais (versão 1.0), redigidos pela equipe técnica a partir dos
 * requisitos do projeto. Devem ser revisados por profissional jurídico antes do uso real
 * (pendência P-10 — inclusive nome e contato do Encarregado de dados).
 */
function Documento({ titulo, children }: { titulo: string; children: ReactNode }) {
  useTituloPagina(titulo);
  return (
    <article className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-[1.75rem]">
        {titulo}
      </h1>
      <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-slate-900">
        Versão 1.0 — rascunho sujeito a revisão jurídica.
      </p>
      <div className="mt-6 space-y-4 leading-relaxed text-slate-800 [&_h2]:mt-8 [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-slate-900 [&_ul]:list-disc [&_ul]:pl-6">
        {children}
      </div>
    </article>
  );
}

export function PaginaTermos() {
  return (
    <Documento titulo="Termos de Uso">
      <p>
        Estes termos regulam o uso da loja virtual Elicibelts. Ao criar uma conta, você declara que
        leu e concorda com eles.
      </p>
      <h2>1. Cadastro</h2>
      <p>
        Você é responsável pela veracidade dos dados informados e pela guarda da sua senha. Cada
        CPF, CNPJ e e-mail pode ter apenas uma conta.
      </p>
      <h2>2. Compras e estoque</h2>
      <p>
        Só vendemos produtos com estoque disponível. Preços, promoções e condições de pagamento são
        exibidos antes da finalização do pedido.
      </p>
      <h2>3. Cancelamento, troca e devolução</h2>
      <ul>
        <li>
          Direito de arrependimento: até 7 dias corridos após o recebimento, com devolução integral
          dos valores, inclusive o frete (Código de Defesa do Consumidor, art. 49).
        </li>
        <li>Pedidos ainda não enviados podem ser cancelados pelo próprio site.</li>
        <li>Produtos com defeito: até 90 dias para reclamação (CDC, art. 26).</li>
      </ul>
      <h2>4. Bloqueio de conta</h2>
      <p>
        Contas usadas de forma fraudulenta ou abusiva podem ser bloqueadas, com registro do motivo.
      </p>
      <h2>5. Contato</h2>
      <p>
        Dados da empresa e canal de atendimento: veja a página{" "}
        <Link to="/trocas-e-devolucoes" className="font-semibold text-primaria-700 underline">
          Trocas, devoluções e contato
        </Link>
        .
      </p>
    </Documento>
  );
}

export function PaginaPrivacidade() {
  return (
    <Documento titulo="Política de Privacidade">
      <p>
        Esta política explica como a Elicibelts trata seus dados pessoais, conforme a Lei Geral de
        Proteção de Dados (Lei 13.709/2018 — LGPD).
      </p>
      <h2>1. Dados coletados</h2>
      <ul>
        <li>Pessoa física: nome, CPF, data de nascimento, e-mail e telefone.</li>
        <li>
          Pessoa jurídica: razão social, CNPJ, inscrição estadual, responsável, e-mail e telefone.
        </li>
        <li>Endereços de entrega e registros de acesso (data, hora e IP), por segurança.</li>
        <li>
          Chave Pix informada por você para receber um estorno (guardada de forma cifrada e usada só
          para essa devolução de valores).
        </li>
      </ul>
      <h2>2. Finalidades e bases legais</h2>
      <ul>
        <li>Executar suas compras e entregas (execução de contrato).</li>
        <li>Emitir notas fiscais e cumprir obrigações legais (obrigação legal).</li>
        <li>Prevenir fraudes e proteger sua conta (legítimo interesse).</li>
      </ul>
      <h2>3. Segurança</h2>
      <p>
        Senhas são armazenadas com criptografia irreversível (Argon2id). O acesso administrativo
        exige verificação em duas etapas, e as ações são registradas em trilha de auditoria.
      </p>
      <h2>4. Seus direitos</h2>
      <p>
        Em “Minha conta → Privacidade” você pode baixar todos os seus dados e excluir sua conta. Na
        exclusão, os dados pessoais são anonimizados; documentos fiscais são mantidos pelo prazo
        exigido em lei (5 anos), com os dados mínimos necessários.
      </p>
      <h2>5. Encarregado de dados (DPO)</h2>
      <p>Nome e contato: a definir (pendência P-10).</p>
    </Documento>
  );
}

/** Dec. 7.962/2013 art. 2º (RN-DEV-09): identificação da empresa e canal de atendimento. */
function IdentificacaoEmpresa() {
  const { dados, carregando } = useCarregar((signal) => posVendaApi.empresa(signal), []);
  if (carregando && !dados) return <Carregando />;
  if (!dados?.razao_social) {
    return <p>Dados da empresa: em cadastro pela loja (pendência P-09).</p>;
  }
  return (
    <address className="not-italic">
      <strong>{dados.razao_social}</strong>
      {dados.nome_fantasia && <> ({dados.nome_fantasia})</>}
      <br />
      {dados.cnpj && (
        <>
          CNPJ {formatarCnpj(dados.cnpj)}
          <br />
        </>
      )}
      {dados.logradouro && (
        <>
          {dados.logradouro}, {dados.numero}
          {dados.complemento ? ` — ${dados.complemento}` : ""} · {dados.bairro} · {dados.cidade}/
          {dados.uf}
          {dados.cep ? ` · CEP ${formatarCep(dados.cep)}` : ""}
          <br />
        </>
      )}
      {dados.telefone && (
        <>
          Telefone: {formatarTelefone(dados.telefone)}
          <br />
        </>
      )}
      {dados.email_atendimento && <>E-mail: {dados.email_atendimento}</>}
    </address>
  );
}

export function PaginaTrocasDevolucoes() {
  return (
    <Documento titulo="Trocas, devoluções e contato">
      <p>
        Seguimos o Código de Defesa do Consumidor (Lei 8.078/1990) e o Decreto 7.962/2013 do
        comércio eletrônico. A mesma política vale para pessoas físicas e empresas.
      </p>
      <h2>1. Cancelar antes do envio</h2>
      <p>
        Enquanto o pedido não for enviado, você cancela em “Minha conta → Pedidos”. Se já pagou, o
        valor é devolvido integralmente: no Pix pela chave ou transferência, você informa uma chave
        Pix para receber; no Pix automático, o valor volta pelo mesmo meio.
      </p>
      <h2>2. Desistência da compra (arrependimento)</h2>
      <p>
        Até 7 dias corridos após o recebimento, sem precisar justificar (CDC, art. 49). Devolvemos o
        valor pago, inclusive o frete de ida, e o frete de retorno é por nossa conta: depois de
        aprovar a solicitação, enviamos as instruções de postagem.
      </p>
      <h2>3. Produto com defeito</h2>
      <p>
        A correia é um bem durável: você tem 90 dias para reclamar, contados do recebimento (defeito
        aparente) ou da data em que percebeu o defeito (defeito oculto) — CDC, art. 26. Se o
        problema não for resolvido em até 30 dias, você escolhe entre a troca, a devolução do valor
        ou o abatimento proporcional do preço (CDC, art. 18).
      </p>
      <h2>4. Como solicitar</h2>
      <ul>
        <li>
          Em “Minha conta → Pedidos”, abra o pedido entregue e clique em “Solicitar devolução”.
        </li>
        <li>Você pode devolver só alguns itens ou parte das unidades.</li>
        <li>A solicitação é confirmada na hora e você acompanha cada etapa pela mesma página.</li>
      </ul>
      <h2>5. Identificação da loja e atendimento</h2>
      <IdentificacaoEmpresa />
    </Documento>
  );
}
