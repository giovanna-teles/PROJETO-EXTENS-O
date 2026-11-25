# 05 — Segurança da Informação e LGPD

Referências: OWASP Top 10 (2021), OWASP ASVS nível 2, LGPD (Lei 13.709/2018), PCI-DSS (escopo reduzido: sem dados de cartão).

## 1. Modelo de ameaças (resumo)
| Ameaça | Exemplo | Controle |
|---|---|---|
| Roubo de conta | Força bruta, senha vazada | Argon2id, rate limit, bloqueio progressivo, 2FA no admin, lista de senhas comuns |
| Sequestro de sessão | XSS lendo token | Cookie `HttpOnly` + `Secure` + `SameSite=Strict`, CSP rígida, sessão revogável |
| CSRF | Site externo dispara uma ação | SameSite=Strict + token CSRF (double-submit) nas requisições de escrita |
| Injeção SQL | Filtro de busca malicioso | Só ORM e consultas parametrizadas. **SQL concatenado é proibido** |
| XSS | Descrição de produto com `<script>` | O React escapa por padrão; o HTML rico é sanitizado no servidor (bleach/nh3); CSP sem `unsafe-inline` |
| IDOR | Cliente acessa o pedido de outro trocando o ID | Toda consulta de cliente filtra por `usuario_id` da sessão; testes específicos |
| Escalada de privilégio | Cliente chama rota `/admin` | Dependência `exigir_admin` em todas as rotas admin, testada automaticamente |
| Fraude de pagamento | Webhook falso marca pedido como pago | Validação de assinatura, idempotência e consulta de confirmação ao gateway |
| Manipulação de preço | Front envia preço adulterado | **O servidor recalcula tudo**; o front só envia IDs e quantidades |
| Condição de corrida | Duas pessoas compram a última unidade | Transação atômica com `UPDATE ... WHERE disponível >= qtd` |
| Upload malicioso | Script disfarçado de imagem | Valida o tipo real (magic bytes), reprocessa com Pillow, limita tamanho, nome aleatório, pasta não executável |
| Vazamento de segredos | Senha commitada no Git | `.env` fora do Git, `.env.example` sem valores, verificação de segredos no pre-commit (gitleaks) |
| Dependências vulneráveis | Biblioteca com CVE | `pip-audit` e `npm audit` no `testar_tudo.ps1`, a cada entrega |
| Perda de dados | Disco falha | Backup diário automático, com retenção de 30 dias e cópia recomendada para outro disco/nuvem |

## 2. Autenticação e sessão
- Senhas com **Argon2id** (parâmetros OWASP). Mínimo de 10 caracteres (RN-CLI-05).
- Login: mensagem genérica ("e-mail ou senha inválidos") para não revelar quais e-mails existem.
- Rate limit de 5 tentativas/min por IP+e-mail. Após 10 falhas, bloqueio progressivo (15 min, depois 1 h).
- Sessão: token aleatório de 256 bits; só o hash SHA-256 fica no banco. Expira em 8 h de inatividade (cliente) ou 30 min (admin). Logout e troca de senha revogam todas as sessões.
- **Admin**: 2FA TOTP obrigatório e códigos de recuperação. O admin é criado só pelo script `criar_admin.py`.
- Tokens de e-mail/senha: uso único; expiram em 24 h (confirmação) e 1 h (redefinição).

## 3. Proteções da aplicação
- Validação de **toda** entrada com Pydantic (tipos, tamanhos, formatos, enums). Rejeita campos desconhecidos.
- Cabeçalhos: `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`.
- CORS: desligado em produção (mesma origem); liberado apenas para o Vite em desenvolvimento.
- Erros: o usuário recebe uma mensagem amigável e um ID de correlação; o stack trace fica **só no log**.
- HTTPS: certificado local (mkcert) para acesso na rede. Se a loja for publicada na internet, via proxy/túnel com TLS (ver R-02).
- Segredos (chave de criptografia, SMTP, tokens de API) somente em variáveis de ambiente (`.env`). Credenciais salvas pelo admin na tela são cifradas com **Fernet (AES-128-CBC + HMAC)**.

## 4. Auditoria e logs
- Logs estruturados JSON (structlog), com rotação diária e retenção de 90 dias.
- **Nunca** são gravados nos logs: senha, token, dados de cartão, CPF/CNPJ completo (mascarado: `***.456.789-**`) ou e-mail completo (`gi***@dominio.com`).
- `logs_auditoria` registra: login/logout/falhas do admin, toda escrita do admin (antes/depois), mudanças de status de pedido, confirmações manuais de pagamento, estornos, exportações de relatórios e solicitações LGPD.

## 5. LGPD
| Princípio / direito | Implementação |
|---|---|
| Base legal | Execução de contrato (compra), obrigação legal (fiscal) e consentimento (marketing, se houver) |
| Transparência | Política de Privacidade e Termos versionados; aceite registrado (`consentimentos`) |
| Minimização | Só coletamos o necessário para vender, entregar e faturar |
| Acesso / portabilidade (art. 18) | "Meus dados" → **Exportar meus dados** (JSON) |
| Correção | Edição de perfil e endereços |
| Eliminação | "Excluir minha conta": **anonimiza** os dados pessoais (nome, e-mail, telefone, endereços). Pedidos e NF-e são mantidos com os dados mínimos exigidos pela legislação fiscal (**5 anos**, CTN art. 173), conforme art. 16, I da LGPD |
| Segurança (art. 46) | Todos os controles deste documento |
| Incidentes (art. 48) | Procedimento documentado no README: conter, avaliar, comunicar à ANPD e aos titulares |
| Encarregado (DPO) | Contato exibido na Política de Privacidade (**pendente: definir nome/e-mail**) |

## 6. Regras "NUNCA FAZER" (segurança)
1. Hardcode de senha, token ou chave em código, teste ou documentação.
2. SQL montado por concatenação ou f-string.
3. Confiar em preço, desconto, total ou perfil enviados pelo front.
4. Armazenar ou trafegar dados de cartão no nosso servidor.
5. Expor stack trace ou mensagem de erro interna ao usuário.
6. Registrar dados pessoais ou sensíveis em log sem mascarar.
7. Desativar validação de certificado em chamadas HTTPS externas.
8. Commitar `.env`, banco de dados, backups ou certificados.
