# 11 — Go-live (colocar a loja no ar)

A versão **v1.0.0** está completa e testada. O que falta para vender de verdade **não é código**: são contas, contratos e dados da empresa (pendências da PO em `09-riscos-e-pendencias.md`).

## 1. Checklist antes de abrir para clientes reais

| # | Item | Responsável | Pendência |
|---|---|---|---|
| 1 | Decidir **onde a loja roda**: este computador com um túnel HTTPS (ex.: Cloudflare Tunnel, gratuito) ou um servidor/nuvem. Com o computador pessoal, a loja sai do ar quando ele desliga. | PO | P-02 |
| 2 | Preencher **Admin → Configurações → Dados da empresa** (razão social, CNPJ, IE, endereço, atendimento) | PO | P-09 |
| 3 | Trocar a **chave Pix e os dados bancários** de demonstração | PO | — |
| 4 | Contratar **provedor de NF-e** + certificado A1, e validar NCM/CFOP/regime com o contador. Até lá: anexar o XML emitido fora. | PO + contador | P-07 |
| 5 | Configurar o **e-mail (SMTP)** e testar em Admin → E-mails | PO | P-08 |
| 6 | (Opcional) Conta no **Melhor Envio** e token no `.env` | PO | P-05 |
| 7 | (Opcional) **Gateway** de pagamento para Pix automático/cartão | PO | P-06 |
| 8 | Revisar com jurídico os **Termos, a Política de Privacidade** e definir o **Encarregado (DPO)** | PO / jurídico | P-10 |
| 9 | Copiar `.env.producao.example` para `.env` e preencher (gerar a `CHAVE_CRIPTOGRAFIA` e guardar uma cópia segura) | Técnico | — |
| 10 | Apontar `PASTA_BACKUPS` para um disco externo ou pasta sincronizada com a nuvem | Técnico | — |
| 11 | Criar o administrador definitivo (`scripts.criar_admin`) e cadastrar o 2FA | PO | — |
| 12 | Rodar `scripts\testar_tudo.ps1` (precisa terminar com **TUDO VERDE**) | Técnico | — |
| 13 | Abrir em modo produção: `scripts\iniciar.ps1 -Modo producao` (com `-Https` para HTTPS local) | Técnico | — |
| 14 | Fazer uma **compra de teste** completa e depois cancelá-la | PO | — |

## 2. Comandos

```powershell
.\scripts\iniciar.ps1 -Modo producao            # loja em http://localhost:8000
.\scripts\iniciar.ps1 -Modo producao -Https     # loja em https://localhost:8000 (certificado local)
.\scripts\backup.ps1                            # backup agora
.\scripts\backup.ps1 -Listar                    # lista os backups
.\scripts\restaurar_backup.ps1 -Arquivo <zip>   # restaura (com a loja FECHADA)
.\scripts\testar_tudo.ps1                       # validação completa
.\scripts\teste_carga.ps1                       # teste de carga (1.000 usuários)
```

O certificado de `-Https` é **autoassinado**: o navegador mostra um aviso, que é normal para uso local. Para clientes reais na internet, o túnel (item 1) já entrega HTTPS válido.

## 3. Capacidade
Neste notebook: **0% de erros com 1.000 usuários simultâneos** e tempo de resposta dentro da meta até cerca de 300 usuários (`docs/relatorios/hardening-etapa-10.md`). Para mais acessos, use um servidor dedicado; se necessário, troque o SQLite por PostgreSQL (só muda a `DATABASE_URL`).

## 4. Procedimento de incidente de segurança (LGPD art. 48)

Um incidente é qualquer acesso indevido, vazamento, perda ou alteração não autorizada de dados pessoais (ex.: senha do admin vazada, computador roubado, backup enviado por engano).

1. **Conter (imediatamente):**
   - Feche a loja (feche as janelas do servidor).
   - Se a senha do admin pode ter vazado: troque-a; o 2FA impede o acesso só com a senha.
   - Se o `.env` ou a chave vazaram: troque a senha SMTP, o token do Melhor Envio e o segredo do webhook.
   - Se um **backup** vazou: ele contém dados de clientes e a chave de criptografia — trate como vazamento do banco.
2. **Avaliar (até 24 h):** o que vazou (quais dados, de quantos clientes), quando e como. Consulte **Admin → Auditoria** e os logs. Registre tudo por escrito.
3. **Comunicar (prazo da ANPD — atualmente até 3 dias úteis quando houver risco relevante aos titulares):**
   - à **ANPD**, pelo formulário de comunicação de incidente no site gov.br/anpd;
   - aos **clientes afetados**, por e-mail, explicando o que aconteceu, os dados envolvidos, os riscos e o que fazer (ex.: trocar senha).
   - O comunicado é feito pelo **Encarregado (DPO)** (pendência P-10).
4. **Corrigir e documentar:** corrija a causa, restaure de um backup se houve perda ou alteração, e guarde o registro do incidente (data, causa, dados, comunicações, medidas) por pelo menos 5 anos.

> Confirme com o jurídico os prazos vigentes da ANPD no momento do incidente.
