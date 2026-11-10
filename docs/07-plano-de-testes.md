# 07 — Plano de Testes

**Regra de ouro (CONTEXTO §9):** nenhum código é entregue (commit na `main`) sem passar por **todas** as camadas de teste, incluindo o **E2E obrigatório**.

## 1. Pirâmide de testes
| Camada | Ferramenta | O que cobre | Meta |
|---|---|---|---|
| Unitário (back) | pytest | Regras de negócio isoladas: cálculo de descontos, máquina de estados, validadores CPF/CNPJ, cálculo de margem, prazos legais | Cobertura ≥ 90% em `servico.py` |
| Integração (back) | pytest + httpx + SQLite temporário | Rotas da API com banco real, autenticação, permissões, transações, integrações via mock | Cobertura total ≥ 80% |
| Unitário (front) | Vitest + Testing Library | Componentes, formulários, máscaras, formatação | Componentes críticos |
| **Sistêmico / E2E** | **Playwright** (Chromium, Firefox, WebKit + viewport mobile) | Jornadas completas no sistema rodando de verdade | 100% das jornadas da seção 3 |
| Acessibilidade | @axe-core/playwright + checagem manual com NVDA | Violações WCAG AA em todas as páginas | **0 violações** críticas/sérias |
| Carga | Locust | 1.000 usuários simultâneos | p95 < 500 ms, erro < 1% |
| Segurança | Testes de integração dedicados + pip-audit/npm audit | IDOR, escalada, CSRF, rate limit, upload | 100% dos cenários do doc 05 |

## 2. Casos obrigatórios de regra de negócio (amostra; a lista cresce a cada etapa)
| ID do teste | Regra | Cenário |
|---|---|---|
| T-EST-01 | RN-EST-01 | Não permite finalizar pedido com quantidade > disponível |
| T-EST-02 | RN-EST-06 | 2 pedidos simultâneos pela última unidade: só um é aceito |
| T-EST-03 | RN-EST-05 | Pedido expirado libera a reserva e muda para CANCELADO |
| T-EST-04 | RN-EST-02 | Toda alteração gera movimentação com saldo antes/depois correto |
| T-PED-01 | RN-PED-01 | Transição inválida (ex.: AGUARDANDO_PAGAMENTO → ENVIADO) é rejeitada |
| T-PED-02 | RN-PED-04 | Não envia sem NF-e autorizada e código de rastreio |
| T-DES-01 | RN-DES-06 | Ordem de aplicação dos descontos; apenas 1 cupom |
| T-DES-02 | RN-DES-02 | Cupom vencido, esgotado, abaixo do mínimo ou fora do escopo é recusado |
| T-DEV-01 | RN-DEV-01 | Arrependimento aceito no 7º dia e recusado no 8º após a entrega |
| T-DEV-02 | RN-DEV-06 | Defeito aceito até 90 dias |
| T-DEV-03 | RN-DEV-02 | Estorno do arrependimento inclui o frete |
| T-FIN-01 | RN-FIN-02 | Pedido pago gera conta a receber + CMV corretos |
| T-FIN-02 | RN-FIN-06 | DRE por competência × caixa por data de pagamento |
| T-SEG-01 | doc 05 | Cliente A não acessa pedido/endereço do cliente B (IDOR) |
| T-SEG-02 | doc 05 | Cliente não acessa nenhuma rota `/admin` |
| T-SEG-03 | doc 05 | Preço adulterado pelo front é ignorado |
| T-SEG-04 | RN-PAG-05 | Webhook repetido não paga duas vezes; webhook sem assinatura válida é rejeitado |

## 3. Jornadas E2E obrigatórias
1. **Cliente PF**: cadastro → confirma e-mail → login → busca no catálogo → filtra → adiciona ao carrinho → aplica cupom → calcula frete → checkout com Pix → pedido criado → (admin confirma pagamento) → acompanha a linha do tempo.
2. **Cliente PJ**: cadastro com CNPJ/IE → compra com boleto.
3. **Admin**: login com 2FA → cadastra produto → registra entrada de estoque → produto aparece no catálogo.
4. **Admin – ciclo do pedido**: pago → em separação → emite NF-e (mock) → gera etiqueta (mock) → enviado → entregue; o cliente vê cada etapa.
5. **Cancelamento** antes do envio → estoque liberado → estorno → e-mail.
6. **Devolução por arrependimento** → aprovada → recebida → estornada → estoque e financeiro atualizados.
7. **Financeiro**: lança conta a pagar → paga → aparece no fluxo de caixa e na DRE.
8. **Relatórios**: exporta vendas em Excel, CSV e PDF e confere o conteúdo.
9. **LGPD**: cliente exporta seus dados e exclui a conta (dados anonimizados).
10. **Responsivo**: jornada 1 em viewport mobile (iPhone/Android).
11. **Acessibilidade**: jornada 1 usando apenas o teclado + axe sem violações.

## 4. Quando cada teste roda
| Momento | O que roda |
|---|---|
| A cada commit (pre-commit) | lint, formatação, tipos e segredos |
| Script `scripts/testar_tudo.ps1` (**obrigatório antes de cada entrega**) | lint + tipos + unitários + integração + front + build + **E2E** + acessibilidade + auditoria de dependências |
| Fim das Etapas 4 e 10 | carga (Locust) com relatório anexado |

## 5. Critério de pronto (Definition of Done) por etapa
- [ ] Funcionalidades da etapa implementadas conforme os RF/RN
- [ ] Testes novos escritos, e **toda** a suíte anterior continua passando (sem regressão)
- [ ] E2E da etapa passando nos 3 navegadores + mobile
- [ ] 0 violações de acessibilidade críticas
- [ ] Lint, tipos e segredos limpos
- [ ] Documentação atualizada
- [ ] Demonstração para a PO e aprovação
