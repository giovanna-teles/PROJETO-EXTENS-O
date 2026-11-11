# 10 — Manual do Administrador

Guia do dia a dia da loja. Para instalar e abrir o sistema, veja `COMO_ABRIR_NO_LOCALHOST.txt`.

## 1. Entrar
1. Acesse a loja e clique em **Entrar**.
2. Informe e-mail e senha. Na segunda tela, digite o **código de 6 dígitos** do aplicativo autenticador do celular.
3. Perdeu o celular? Use um dos **8 códigos de recuperação** (cada um vale uma vez).
4. Por segurança, a sessão do admin expira após **30 minutos** sem uso.

## 2. Painel (primeira tela)
Mostra vendas do dia e do mês, ticket médio, contas a pagar, pedidos em andamento e o gráfico de faturamento. **Avisos amarelos/vermelhos no topo** indicam o que precisa de ação: comprovantes para conferir, devoluções, estornos, e-mails que falharam e produtos abaixo do estoque mínimo. Cada aviso tem um link direto.

## 3. Rotina diária recomendada
| Quando | O quê | Onde |
|---|---|---|
| Manhã | Ler o e-mail “Contas a pagar” (chega às 7 h) | Seu e-mail |
| Manhã e tarde | Conferir comprovantes de Pix/transferência no extrato e **Confirmar pagamento** | Pedidos → filtro “comprovante aguardando conferência” |
| Ao separar | **Iniciar separação** → emitir/anexar a **NF-e** → gerar etiqueta ou informar rastreio → **Marcar como enviado** | Pedidos → (pedido) |
| Ao receber aviso de entrega | **Confirmar entrega** (com Melhor Envio é automático) | Pedidos → (pedido) |
| Diariamente | Analisar devoluções e fazer os estornos pendentes | Pós-venda |
| Semanalmente | Copiar a pasta de backups para outro disco ou nuvem | Backup |

## 4. Pedidos
- **Status:** Aguardando pagamento → Pago → Em separação → Enviado → Entregue (ou Cancelado / Devolvido).
- **Pix pela chave e transferência:** o cliente envia o comprovante; confira no extrato e clique em **Confirmar pagamento**. Só então o estoque é baixado.
- **Pedido não pago no prazo** é cancelado sozinho e o estoque volta para a venda. Se o cliente enviou comprovante, o prazo fica suspenso até você conferir.
- **Cancelar pedido pago (antes do envio):** o estoque volta e fica registrado um **estorno integral**. Faça o Pix para a chave informada pelo cliente e clique em **Registrar estorno feito**, anexando o comprovante.
- **Observação interna:** anotações que o cliente não vê.

## 5. NF-e e envio
- A **NF-e é obrigatória** para enviar. Enquanto não houver provedor de NF-e contratado (P-07), emita a nota no emissor da SEFAZ ou com o contador e use **Anexar XML de NF-e emitida fora** — o sistema confere a chave e o cliente.
- A NF-e pode ser **cancelada em até 24 h** e antes do envio. Depois disso, é preciso NF-e de devolução.
- **Etiqueta:** com conta no Melhor Envio, **Gerar etiqueta** compra e imprime pelo sistema. Sem conta, compre nos Correios/transportadora e use **Informar código de rastreio** (informe o custo para o relatório de fretes).

## 6. Devoluções (CDC — vale para PF e PJ)
- **Arrependimento:** até 7 dias após a entrega, sem justificativa. **Defeito:** até 90 dias da data em que o cliente percebeu.
- Fluxo: **Aprovar** (escreva as instruções de postagem — o frete de retorno é da loja) → **Registrar recebimento** (escolha: volta ao estoque ou avariado) → **Registrar estorno feito**.
- O valor sugerido é a parte paga pelos itens; na devolução total, inclui o frete de ida. Você pode ajustar ao aprovar.
- **Recusar** exige justificativa, que o cliente vê.

## 7. Produtos e estoque
- **Produto vendido não pode ser excluído**, só inativado (preserva o histórico e a NF-e).
- **Entrada de estoque** com custo atualiza o **custo médio** do produto e pode gerar a **conta a pagar** ao fornecedor.
- Ajustes e perdas exigem motivo. Todo movimento fica registrado.
- **Planilha (Relatórios → Planilha de produtos):** exporte, edite no Excel e importe de volta. Confira a prévia; com qualquer erro, nada é gravado.

## 8. Financeiro
- Vendas pagas, frete, taxas, etiquetas e estornos entram **sozinhos**.
- Lance aluguel, energia, salários etc. em **Contas a pagar e receber** (marque “Repetir todo mês” para recorrentes).
- **Nada é apagado:** lançamentos errados são cancelados com motivo.
- **Impostos na DRE:** informe a alíquota estimada (com o contador) em Financeiro → Cadastros; a guia real (DAS) é lançada como conta a pagar.

## 9. Relatórios
15 relatórios em **Relatórios**, com período, na tela ou em **Excel, CSV ou PDF**. “Venda” = pedido pago no período (sem testes e sem cancelados).

## 10. Configurações
Dados da empresa (aparecem no site e na NF-e), CEP de origem, frete grátis, tabela de frete, formas de pagamento e prazos. **Antes de vender de verdade, troque a chave Pix e os dados bancários de demonstração.**

## 11. E-mails
**E-mails** mostra a situação do envio e os que falharam (botão **Reenviar**). Use **Enviar e-mail de teste para mim** depois de configurar o SMTP.

## 12. Backup
Automático todo dia (30 dias guardados). **Fazer backup agora** antes de mudanças grandes. Para restaurar, feche a loja e rode `scripts\restaurar_backup.ps1` (veja `COMO_ABRIR_NO_LOCALHOST.txt`).

## 13. Clientes, auditoria e LGPD
- **Clientes:** consultar, bloquear e desbloquear (com motivo).
- **Auditoria:** toda ação do admin e eventos sensíveis ficam registrados.
- O cliente pode baixar e excluir os próprios dados em “Minha conta → Privacidade”. Pedidos e notas são mantidos com os dados mínimos pelo prazo fiscal (5 anos).
- Em caso de **incidente de segurança**, siga o `docs/11-go-live.md`, seção 4.
