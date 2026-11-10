import type { ReactNode } from "react";

import { useTituloPagina } from "../../hooks/useTituloPagina";

/**
 * RASCUNHOS dos documentos legais (versão 1.0), redigidos pela equipe técnica a partir dos
 * requisitos do projeto. Devem ser revisados por profissional jurídico antes do uso real
 * (pendência P-10 — inclusive nome e contato do Encarregado de dados).
 */
function Documento({ titulo, children }: { titulo: string; children: ReactNode }) {
  useTituloPagina(titulo);
  return (
    <article className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold text-primaria-900">{titulo}</h1>
      <p className="mt-2 rounded-lg bg-secundaria-100 px-4 py-2 text-slate-900">
        Versão 1.0 — rascunho sujeito a revisão jurídica.
      </p>
      <div className="mt-6 space-y-4 leading-relaxed text-slate-800 [&_h2]:mt-8 [&_h2]:text-xl [&_h2]:font-bold [&_h2]:text-primaria-900 [&_ul]:list-disc [&_ul]:pl-6">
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
      <p>Dados da empresa e canal de atendimento: a definir (pendente de informação da empresa).</p>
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
