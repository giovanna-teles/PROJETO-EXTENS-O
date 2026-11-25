# Relatório — 1º teste de carga (Etapa 4)

| Item | Valor |
|---|---|
| Data | 11/11/2026 |
| Requisito | RNF-01: p95 < 500 ms e erros < 1% com 1.000 usuários simultâneos |
| Ferramenta | Locust (`scripts/teste_carga.ps1`, cenário em `backend/testes/carga/locustfile.py`) |
| Máquina | Notebook Intel i7-10510U (4 núcleos / 8 threads, 1,8 GHz), 20 GB RAM, Windows 11 |
| Servidor | Uvicorn em modo produção, 4 processos, SQLite (WAL), banco separado com o catálogo de demonstração |
| Observação importante | **O gerador de carga roda na MESMA máquina** e ocupa cerca de 1 núcleo inteiro |

## Cenário
Cada usuário virtual simula uma pessoa navegando, com 1 a 3 segundos de "leitura" entre cliques:
- catálogo com filtros e ordenação (peso 5);
- vitrine e página do produto (peso 3 cada);
- simulação de carrinho (peso 2);
- opções de filtro (peso 1).

O frete fica de fora do cenário porque tem limite de requisições por IP (proteção contra abuso), e todos os usuários simulados saem do mesmo IP.

## Resultados

| Usuários | Requisições | Erros | Mediana | p95 | p99 | Vazão | Meta RNF-01 |
|---|---|---|---|---|---|---|---|
| 1.000 (antes das otimizações) | 27.599 | 0% | 2,1 s | 6,1 s | 8,9 s | 232 req/s | ❌ p95 |
| **300** | 12.837 | **0%** | 11 ms | **170 ms** | 490 ms | 144 req/s | ✅ |
| **1.000 (final)** | 32.128 | **0%** | 1,3 s | **2,7 s** | 3,8 s | 267 req/s | ❌ p95 / ✅ erros |

## Otimizações feitas nesta etapa
1. **Cache de curta duração (30 s) das respostas públicas** (vitrine, filtros, listagem e página do produto), guardadas já em JSON. O cache é limpo a cada alteração de catálogo ou estoque. A disponibilidade exibida pode atrasar alguns segundos, mas isso não gera venda sem estoque: ela é revalidada no checkout e de forma atômica no pedido (RN-EST-06).
2. **Gzip no nível 5** (o padrão era 9): praticamente o mesmo tamanho, com bem menos processamento.
3. **Keep-alive de 75 s** no servidor. Isso eliminou as falhas de "conexão encerrada" que apareciam em requisições POST.

## Análise
- **Estabilidade:** com 1.000 usuários, **nenhuma requisição falhou**. O sistema não cai nem perde dados sob carga; apenas responde mais devagar.
- **Gargalo:** o processador da máquina. Mesmo as respostas que vêm do cache (sem acessar o banco) chegam a cerca de 1,3 s com 1.000 usuários, porque o servidor e o gerador de carga disputam os mesmos 4 núcleos. Aumentar para 6 processos piorou o resultado (p95 de 3,6 s).
- **Capacidade medida nesta máquina:** cerca de **300 usuários simultâneos dentro da meta** (p95 de 170 ms).
- **Variação:** as medições oscilaram bastante entre rodadas (p95 de 1,6 s a 3,6 s com a mesma configuração). Isso é típico de notebook, que reduz a velocidade do processador quando esquenta.

## Recomendações (para a Etapa 10 / go-live)
1. **Medir com o gerador de carga em outra máquina.** Hoje parte do processador é consumida pelo próprio teste, e o número real do servidor é melhor que o medido.
2. **Usar um servidor dedicado para 1.000 usuários reais.** Um servidor Linux de 4 a 8 núcleos, onde o Uvicorn usa o laço de eventos `uvloop`, que não existe no Windows. Se necessário, trocar o SQLite por PostgreSQL, que só exige mudar a `DATABASE_URL` (RNF-11).
3. **Repetir o teste na Etapa 10**, já com pedidos e pagamentos, incluindo escritas concorrentes.

> Conclusão: a meta de **erros** foi atingida com 1.000 usuários; a meta de **tempo de resposta** foi atingida até cerca de 300 usuários **neste notebook**. Esse resultado reforça o risco R-01 (docs/09) e a decisão pendente P-02 sobre onde a loja vai rodar em produção.
