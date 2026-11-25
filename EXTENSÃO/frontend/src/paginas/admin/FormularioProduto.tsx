import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import type { ReactNode } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { CaixaSelecao } from "../../componentes/formulario/CaixaSelecao";
import { CLASSE_ENTRADA, Campo } from "../../componentes/formulario/Campo";
import { CampoSelecao } from "../../componentes/formulario/CampoSelecao";
import { Alerta } from "../../componentes/ui/Alerta";
import { Botao } from "../../componentes/ui/Botao";
import type { Categoria, Marca, ProdutoAdmin, ProdutoEntrada } from "../../servicos/tiposCatalogo";
import { centavosParaReais, reaisParaCentavos } from "../../utilitarios/dinheiro";
import { aplicarErrosApi } from "../../utilitarios/erros";

// ---------------------------------------------------------------- conversões texto <-> números

const inteiro = (v: string) => (v.trim() === "" ? null : Number.parseInt(v, 10));
const decimal = (v: string) => (v.trim() === "" ? null : Number(v.replace(",", ".")));
const texto = (v: string) => v.trim() || null;
const ehInteiro = (v: string) => /^-?\d+$/.test(v.trim());
const ehDecimal = (v: string) => /^\d+([.,]\d+)?$/.test(v.trim());

function isoParaLocal(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
const localParaIso = (v: string) => (v ? new Date(v).toISOString() : null);

function extrasParaTexto(extras: Record<string, string> | null): string {
  return Object.entries(extras ?? {})
    .map(([chave, valor]) => `${chave}: ${valor}`)
    .join("\n");
}
function textoParaExtras(valor: string): Record<string, string> | null {
  const pares = valor
    .split("\n")
    .map((linha) => linha.split(/:(.*)/s).map((parte) => parte.trim()))
    .filter(([chave, conteudo]) => chave && conteudo) as [string, string][];
  return pares.length ? Object.fromEntries(pares) : null;
}

// ------------------------------------------------------------------------------------- esquema

const opcional = (validar: (v: string) => boolean, mensagem: string) =>
  z.string().refine((v) => v.trim() === "" || validar(v), mensagem);
const obrigatorioInteiro = (mensagem: string) =>
  z.string().refine((v) => ehInteiro(v) && Number(v) > 0, mensagem);
const dinheiro = (obrigatorio: boolean) =>
  z
    .string()
    .refine(
      (v) => (!obrigatorio && v.trim() === "") || reaisParaCentavos(v) !== null,
      "Informe um valor em reais, ex.: 28,90",
    );

const esquema = z
  .object({
    sku: z
      .string()
      .trim()
      .regex(/^[A-Za-z0-9\-_.]{3,40}$/, "Use de 3 a 40 letras, números, - _ ."),
    nome: z.string().trim().min(3, "Informe o nome (mínimo 3 caracteres)."),
    descricao: z.string(),
    categoria_id: z.string().min(1, "Selecione a categoria."),
    marca_id: z.string().min(1, "Selecione a marca."),
    codigo_fabricante: z.string(),
    referencias_cruzadas: z.string(),
    gtin_ean: opcional(
      (v) => /^(\d{8}|\d{12,14})$/.test(v.replace(/\D/g, "")),
      "GTIN/EAN deve ter 8, 12, 13 ou 14 dígitos.",
    ),
    aplicacao: z.string(),
    perfil: z.string(),
    comprimento_mm: opcional(ehInteiro, "Use um número inteiro."),
    tipo_medida_comprimento: z.string(),
    largura_mm: opcional(ehDecimal, "Use um número (ex.: 12,7)."),
    altura_mm: opcional(ehDecimal, "Use um número (ex.: 8)."),
    passo_mm: opcional(ehDecimal, "Use um número (ex.: 8)."),
    numero_dentes: opcional(ehInteiro, "Use um número inteiro."),
    numero_nervuras: opcional(ehInteiro, "Use um número inteiro."),
    numero_bandas: opcional(ehInteiro, "Use um número inteiro."),
    material: z.string(),
    material_cordonel: z.string(),
    temperatura_min_c: opcional(ehInteiro, "Use um número inteiro."),
    temperatura_max_c: opcional(ehInteiro, "Use um número inteiro."),
    velocidade_max_ms: opcional(ehDecimal, "Use um número."),
    resistente_oleo: z.boolean(),
    resistente_calor: z.boolean(),
    antiestatica: z.boolean(),
    norma_tecnica: z.string(),
    especificacoes_extras: z.string(),
    ncm: z.string().refine((v) => v.replace(/\D/g, "").length === 8, "NCM deve ter 8 dígitos."),
    cest: opcional((v) => v.replace(/\D/g, "").length === 7, "CEST deve ter 7 dígitos."),
    origem_mercadoria: z.string(),
    unidade_comercial: z.string(),
    peso_gramas: obrigatorioInteiro("Informe o peso em gramas (obrigatório para o frete)."),
    embalagem_altura_mm: obrigatorioInteiro("Obrigatório para o frete."),
    embalagem_largura_mm: obrigatorioInteiro("Obrigatório para o frete."),
    embalagem_comprimento_mm: obrigatorioInteiro("Obrigatório para o frete."),
    preco_custo: dinheiro(true),
    preco_venda: dinheiro(true),
    preco_promocional: dinheiro(false),
    promocao_inicio_em: z.string(),
    promocao_fim_em: z.string(),
    estoque_minimo: z
      .string()
      .refine((v) => ehInteiro(v) && Number(v) >= 0, "Use um número inteiro."),
    localizacao_estoque: z.string(),
    eh_ativo: z.boolean(),
    eh_destaque: z.boolean(),
  })
  .superRefine((d, ctx) => {
    const venda = reaisParaCentavos(d.preco_venda);
    const promo = reaisParaCentavos(d.preco_promocional);
    if (venda === 0)
      ctx.addIssue({
        code: "custom",
        path: ["preco_venda"],
        message: "O preço deve ser maior que zero.",
      });
    if (promo !== null && venda !== null && promo >= venda)
      ctx.addIssue({
        code: "custom",
        path: ["preco_promocional"],
        message: "Deve ser menor que o preço de venda.",
      });
    if (promo === null && (d.promocao_inicio_em || d.promocao_fim_em))
      ctx.addIssue({
        code: "custom",
        path: ["preco_promocional"],
        message: "Informe o preço promocional.",
      });
    if (d.promocao_inicio_em && d.promocao_fim_em && d.promocao_fim_em <= d.promocao_inicio_em)
      ctx.addIssue({
        code: "custom",
        path: ["promocao_fim_em"],
        message: "O fim deve ser depois do início.",
      });
  });
export type DadosFormulario = z.infer<typeof esquema>;

function valoresIniciais(p: ProdutoAdmin | null): DadosFormulario {
  const t = (v: string | null | undefined) => v ?? "";
  const n = (v: number | null | undefined) =>
    v === null || v === undefined ? "" : String(v).replace(".", ",");
  return {
    sku: t(p?.sku), nome: t(p?.nome), descricao: t(p?.descricao),
    categoria_id: p ? String(p.categoria.id) : "", marca_id: p ? String(p.marca.id) : "",
    codigo_fabricante: t(p?.codigo_fabricante), referencias_cruzadas: t(p?.referencias_cruzadas),
    gtin_ean: t(p?.gtin_ean), aplicacao: p?.aplicacao ?? "INDUSTRIAL", perfil: t(p?.perfil),
    comprimento_mm: n(p?.comprimento_mm), tipo_medida_comprimento: t(p?.tipo_medida_comprimento),
    largura_mm: n(p?.largura_mm), altura_mm: n(p?.altura_mm), passo_mm: n(p?.passo_mm),
    numero_dentes: n(p?.numero_dentes), numero_nervuras: n(p?.numero_nervuras),
    numero_bandas: n(p?.numero_bandas), material: t(p?.material),
    material_cordonel: t(p?.material_cordonel), temperatura_min_c: n(p?.temperatura_min_c),
    temperatura_max_c: n(p?.temperatura_max_c), velocidade_max_ms: n(p?.velocidade_max_ms),
    resistente_oleo: p?.resistente_oleo ?? false, resistente_calor: p?.resistente_calor ?? false,
    antiestatica: p?.antiestatica ?? false, norma_tecnica: t(p?.norma_tecnica),
    especificacoes_extras: extrasParaTexto(p?.especificacoes_extras ?? null),
    ncm: t(p?.ncm), cest: t(p?.cest), origem_mercadoria: String(p?.origem_mercadoria ?? 0),
    unidade_comercial: p?.unidade_comercial ?? "UN", peso_gramas: n(p?.peso_gramas),
    embalagem_altura_mm: n(p?.embalagem_altura_mm), embalagem_largura_mm: n(p?.embalagem_largura_mm),
    embalagem_comprimento_mm: n(p?.embalagem_comprimento_mm),
    preco_custo: centavosParaReais(p?.preco_custo_centavos), preco_venda: centavosParaReais(p?.preco_venda_centavos),
    preco_promocional: centavosParaReais(p?.preco_promocional_centavos),
    promocao_inicio_em: isoParaLocal(p?.promocao_inicio_em ?? null),
    promocao_fim_em: isoParaLocal(p?.promocao_fim_em ?? null),
    estoque_minimo: String(p?.estoque_minimo ?? 0), localizacao_estoque: t(p?.localizacao_estoque),
    eh_ativo: p?.eh_ativo ?? true, eh_destaque: p?.eh_destaque ?? false,
  }; // prettier-ignore
}

export function paraEntrada(d: DadosFormulario): ProdutoEntrada {
  return {
    sku: d.sku.trim(), nome: d.nome.trim(), descricao: texto(d.descricao),
    categoria_id: Number(d.categoria_id), marca_id: Number(d.marca_id),
    codigo_fabricante: texto(d.codigo_fabricante), referencias_cruzadas: texto(d.referencias_cruzadas),
    gtin_ean: texto(d.gtin_ean), aplicacao: d.aplicacao, perfil: texto(d.perfil),
    comprimento_mm: inteiro(d.comprimento_mm), tipo_medida_comprimento: texto(d.tipo_medida_comprimento),
    largura_mm: decimal(d.largura_mm), altura_mm: decimal(d.altura_mm), passo_mm: decimal(d.passo_mm),
    numero_dentes: inteiro(d.numero_dentes), numero_nervuras: inteiro(d.numero_nervuras),
    numero_bandas: inteiro(d.numero_bandas), material: texto(d.material),
    material_cordonel: texto(d.material_cordonel), temperatura_min_c: inteiro(d.temperatura_min_c),
    temperatura_max_c: inteiro(d.temperatura_max_c), velocidade_max_ms: decimal(d.velocidade_max_ms),
    resistente_oleo: d.resistente_oleo, resistente_calor: d.resistente_calor,
    antiestatica: d.antiestatica, norma_tecnica: texto(d.norma_tecnica),
    especificacoes_extras: textoParaExtras(d.especificacoes_extras),
    ncm: d.ncm, cest: texto(d.cest), origem_mercadoria: Number(d.origem_mercadoria),
    unidade_comercial: d.unidade_comercial, peso_gramas: Number(d.peso_gramas),
    embalagem_altura_mm: Number(d.embalagem_altura_mm), embalagem_largura_mm: Number(d.embalagem_largura_mm),
    embalagem_comprimento_mm: Number(d.embalagem_comprimento_mm),
    preco_custo_centavos: reaisParaCentavos(d.preco_custo) ?? 0,
    preco_venda_centavos: reaisParaCentavos(d.preco_venda) ?? 0,
    preco_promocional_centavos: reaisParaCentavos(d.preco_promocional),
    promocao_inicio_em: localParaIso(d.promocao_inicio_em), promocao_fim_em: localParaIso(d.promocao_fim_em),
    estoque_minimo: Number(d.estoque_minimo), localizacao_estoque: texto(d.localizacao_estoque),
    eh_ativo: d.eh_ativo, eh_destaque: d.eh_destaque,
  }; // prettier-ignore
}

/** Campos do formulário que a API pode apontar com erro (para exibir no lugar certo). */
const MAPA_CAMPOS_API: Record<string, keyof DadosFormulario> = {
  preco_custo_centavos: "preco_custo",
  preco_venda_centavos: "preco_venda",
  preco_promocional_centavos: "preco_promocional",
};

function Grupo({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <fieldset className="rounded-xl bg-white p-5 shadow-sm">
      <legend className="px-1 text-base font-semibold text-slate-900">{titulo}</legend>
      <div className="mt-2 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{children}</div>
    </fieldset>
  );
}

export function FormularioProduto({
  produto,
  categorias,
  marcas,
  aoSalvar,
}: {
  produto: ProdutoAdmin | null;
  categorias: Categoria[];
  marcas: Marca[];
  aoSalvar: (dados: ProdutoEntrada) => Promise<void>;
}) {
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<DadosFormulario>({
    resolver: zodResolver(esquema),
    defaultValues: valoresIniciais(produto),
  });
  const erro = (campo: keyof DadosFormulario) => errors[campo]?.message;

  const enviar = async (dados: DadosFormulario) => {
    setErroGeral(null);
    try {
      await aoSalvar(paraEntrada(dados));
    } catch (falha) {
      const campos = [...Object.keys(esquema.shape), ...Object.keys(MAPA_CAMPOS_API)];
      const mensagem = aplicarErrosApi(
        falha,
        (campo, opcoes) => {
          const nome = MAPA_CAMPOS_API[campo as string] ?? (campo as keyof DadosFormulario);
          setError(nome, opcoes);
        },
        campos,
      );
      setErroGeral(mensagem ?? "Verifique os campos destacados.");
    }
  };

  return (
    <form
      noValidate
      onSubmit={handleSubmit(enviar, () => setErroGeral("Verifique os campos destacados."))}
      className="space-y-6"
    >
      {erroGeral && (
        <Alerta tipo="erro" focar>
          {erroGeral}
        </Alerta>
      )}

      <Grupo titulo="Identificação">
        <Campo rotulo="SKU (código interno)" obrigatorio erro={erro("sku")} {...register("sku")} />
        <Campo
          rotulo="Nome"
          obrigatorio
          className="sm:col-span-2 lg:col-span-3"
          erro={erro("nome")}
          {...register("nome")}
        />
        <CampoSelecao
          rotulo="Categoria"
          obrigatorio
          erro={erro("categoria_id")}
          opcoes={[
            { valor: "", texto: "Selecione" },
            ...categorias.map((c) => ({ valor: String(c.id), texto: c.nome })),
          ]}
          {...register("categoria_id")}
        />
        <CampoSelecao
          rotulo="Marca"
          obrigatorio
          erro={erro("marca_id")}
          opcoes={[
            { valor: "", texto: "Selecione" },
            ...marcas.map((m) => ({ valor: String(m.id), texto: m.nome })),
          ]}
          {...register("marca_id")}
        />
        <Campo
          rotulo="Código do fabricante"
          erro={erro("codigo_fabricante")}
          {...register("codigo_fabricante")}
        />
        <Campo
          rotulo="GTIN / EAN"
          inputMode="numeric"
          erro={erro("gtin_ean")}
          {...register("gtin_ean")}
        />
        <CampoSelecao
          rotulo="Aplicação"
          opcoes={[
            { valor: "INDUSTRIAL", texto: "Industrial" },
            { valor: "AGRICOLA", texto: "Agrícola" },
            { valor: "AUTOMOTIVA", texto: "Automotiva" },
            { valor: "LINHA_BRANCA", texto: "Linha branca" },
            { valor: "OUTRA", texto: "Outra" },
          ]}
          {...register("aplicacao")}
        />
        <Campo
          rotulo="Equivalências (outras marcas)"
          dica="Separe por vírgula. Melhora a busca."
          className="sm:col-span-2 lg:col-span-3"
          erro={erro("referencias_cruzadas")}
          {...register("referencias_cruzadas")}
        />
        <div className="sm:col-span-2 lg:col-span-4">
          <label htmlFor="descricao-produto" className="mb-1 block font-semibold text-slate-800">
            Descrição
          </label>
          <textarea
            id="descricao-produto"
            rows={4}
            className={CLASSE_ENTRADA}
            {...register("descricao")}
          />
        </div>
      </Grupo>

      <Grupo titulo="Ficha técnica">
        <Campo
          rotulo="Perfil"
          placeholder="A, SPZ, 8M…"
          erro={erro("perfil")}
          {...register("perfil")}
        />
        <Campo
          rotulo="Comprimento (mm)"
          inputMode="numeric"
          erro={erro("comprimento_mm")}
          {...register("comprimento_mm")}
        />
        <CampoSelecao
          rotulo="Tipo de medida"
          opcoes={[
            { valor: "", texto: "Não informado" },
            { valor: "INTERNO", texto: "Interno (Li)" },
            { valor: "PRIMITIVO", texto: "Primitivo (Lp/Ld)" },
            { valor: "EXTERNO", texto: "Externo (La)" },
          ]}
          {...register("tipo_medida_comprimento")}
        />
        <Campo
          rotulo="Largura (mm)"
          inputMode="decimal"
          erro={erro("largura_mm")}
          {...register("largura_mm")}
        />
        <Campo
          rotulo="Altura (mm)"
          inputMode="decimal"
          erro={erro("altura_mm")}
          {...register("altura_mm")}
        />
        <Campo
          rotulo="Passo (mm)"
          inputMode="decimal"
          dica="Sincronizadoras"
          erro={erro("passo_mm")}
          {...register("passo_mm")}
        />
        <Campo
          rotulo="Nº de dentes"
          inputMode="numeric"
          erro={erro("numero_dentes")}
          {...register("numero_dentes")}
        />
        <Campo
          rotulo="Nº de nervuras"
          inputMode="numeric"
          dica="Poly-V"
          erro={erro("numero_nervuras")}
          {...register("numero_nervuras")}
        />
        <Campo
          rotulo="Nº de bandas"
          inputMode="numeric"
          erro={erro("numero_bandas")}
          {...register("numero_bandas")}
        />
        <Campo rotulo="Material" erro={erro("material")} {...register("material")} />
        <Campo
          rotulo="Cordonel"
          erro={erro("material_cordonel")}
          {...register("material_cordonel")}
        />
        <Campo rotulo="Norma técnica" erro={erro("norma_tecnica")} {...register("norma_tecnica")} />
        <Campo
          rotulo="Temperatura mínima (°C)"
          inputMode="numeric"
          erro={erro("temperatura_min_c")}
          {...register("temperatura_min_c")}
        />
        <Campo
          rotulo="Temperatura máxima (°C)"
          inputMode="numeric"
          erro={erro("temperatura_max_c")}
          {...register("temperatura_max_c")}
        />
        <Campo
          rotulo="Velocidade máx. (m/s)"
          inputMode="decimal"
          erro={erro("velocidade_max_ms")}
          {...register("velocidade_max_ms")}
        />
        <div className="flex flex-col gap-2">
          <CaixaSelecao {...register("resistente_oleo")}>Resistente a óleo</CaixaSelecao>
          <CaixaSelecao {...register("resistente_calor")}>Resistente ao calor</CaixaSelecao>
          <CaixaSelecao {...register("antiestatica")}>Antiestática</CaixaSelecao>
        </div>
        <div className="sm:col-span-2 lg:col-span-4">
          <label htmlFor="extras-produto" className="mb-1 block font-semibold text-slate-800">
            Outras especificações
          </label>
          <textarea
            id="extras-produto"
            rows={3}
            aria-describedby="extras-dica"
            placeholder={"Cor: Preta\nAcabamento: Envelopada"}
            className={CLASSE_ENTRADA}
            {...register("especificacoes_extras")}
          />
          <p id="extras-dica" className="mt-1 text-sm text-slate-600">
            Uma por linha, no formato “Nome: valor”.
          </p>
        </div>
      </Grupo>

      <Grupo titulo="Fiscal (NF-e)">
        <Campo
          rotulo="NCM"
          obrigatorio
          inputMode="numeric"
          dica="Correias: 4010.3x — confirme com o contador."
          erro={erro("ncm")}
          {...register("ncm")}
        />
        <Campo rotulo="CEST" inputMode="numeric" erro={erro("cest")} {...register("cest")} />
        <CampoSelecao
          rotulo="Origem da mercadoria"
          opcoes={[
            { valor: "0", texto: "0 — Nacional" },
            { valor: "1", texto: "1 — Importação direta" },
            { valor: "2", texto: "2 — Importada (mercado interno)" },
          ]}
          {...register("origem_mercadoria")}
        />
        <CampoSelecao
          rotulo="Unidade"
          opcoes={[
            { valor: "UN", texto: "UN — unidade" },
            { valor: "PC", texto: "PC — peça" },
            { valor: "JG", texto: "JG — jogo" },
          ]}
          {...register("unidade_comercial")}
        />
      </Grupo>

      <Grupo titulo="Logística (frete)">
        <Campo
          rotulo="Peso (g)"
          obrigatorio
          inputMode="numeric"
          erro={erro("peso_gramas")}
          {...register("peso_gramas")}
        />
        <Campo
          rotulo="Embalagem — altura (mm)"
          obrigatorio
          inputMode="numeric"
          erro={erro("embalagem_altura_mm")}
          {...register("embalagem_altura_mm")}
        />
        <Campo
          rotulo="Embalagem — largura (mm)"
          obrigatorio
          inputMode="numeric"
          erro={erro("embalagem_largura_mm")}
          {...register("embalagem_largura_mm")}
        />
        <Campo
          rotulo="Embalagem — comprimento (mm)"
          obrigatorio
          inputMode="numeric"
          erro={erro("embalagem_comprimento_mm")}
          {...register("embalagem_comprimento_mm")}
        />
      </Grupo>

      <Grupo titulo="Preços e estoque">
        <Campo
          rotulo="Preço de custo (R$)"
          obrigatorio
          inputMode="decimal"
          erro={erro("preco_custo")}
          {...register("preco_custo")}
        />
        <Campo
          rotulo="Preço de venda (R$)"
          obrigatorio
          inputMode="decimal"
          erro={erro("preco_venda")}
          {...register("preco_venda")}
        />
        <Campo
          rotulo="Preço promocional (R$)"
          inputMode="decimal"
          erro={erro("preco_promocional")}
          {...register("preco_promocional")}
        />
        <div />
        <Campo
          rotulo="Promoção — início"
          type="datetime-local"
          dica="Vazio: começa já."
          erro={erro("promocao_inicio_em")}
          {...register("promocao_inicio_em")}
        />
        <Campo
          rotulo="Promoção — fim"
          type="datetime-local"
          dica="Vazio: sem prazo."
          erro={erro("promocao_fim_em")}
          {...register("promocao_fim_em")}
        />
        <Campo
          rotulo="Estoque mínimo"
          inputMode="numeric"
          dica="Abaixo disso, aparece alerta."
          erro={erro("estoque_minimo")}
          {...register("estoque_minimo")}
        />
        <Campo
          rotulo="Localização no estoque"
          placeholder="Ex.: Prateleira B3"
          erro={erro("localizacao_estoque")}
          {...register("localizacao_estoque")}
        />
        <div className="flex flex-col gap-2 sm:col-span-2">
          <CaixaSelecao {...register("eh_ativo")}>Ativo (aparece na loja)</CaixaSelecao>
          <CaixaSelecao {...register("eh_destaque")}>Destaque na página inicial</CaixaSelecao>
        </div>
      </Grupo>

      <div className="sticky bottom-0 flex justify-end gap-3 border-t border-slate-200 bg-slate-50/95 py-3">
        <Botao type="submit" carregando={isSubmitting}>
          {produto ? "Salvar alterações" : "Cadastrar produto"}
        </Botao>
      </div>
    </form>
  );
}
