# Aprenda com o Nico — site educacional (v1 reduzida)

Site estático em português com dados oficiais do Banco Central e do Tesouro
Nacional, calculadoras genéricas e educação para iniciantes. **Não é
recomendação de investimento**: sem sinais, rankings, preço-teto, ativo atual,
setup ou oferta de instituição. Título de trabalho; para trocar, procure
"Aprenda com o Nico" em `site/*.html`.

Construído localmente em 17/12/2026. Nada aqui publica sozinho: a ligação com
as contas é o passo manual no fim deste arquivo.

## Arquitetura

- `scripts/coletar.py` — Python, só biblioteca padrão. Recoleta das fontes
  originais liberadas (um serviço externo não acessa espaços privados de
  ninguém), valida faixa/data/colunas e grava `site/dados/*.json`. Fonte que
  falha mantém o último dado bom, marcado `indisponivel`; 429/403 interrompe
  a coleta daquela fonte, sem contorno.
- `.github/workflows/atualizar.yml` — GitHub Actions todos os dias, 10:00 UTC
  (07:00 em America/Sao_Paulo), timeout de 15 min, concorrência única, testes
  antes da coleta e commit só se os dados mudarem. `workflow_dispatch` para
  manutenção. Não depende de assistente nem de aprovação diária. O GitHub pode
  atrasar crons; a tela mostra o horário real da coleta.
- `site/` — HTML/CSS/JS sem dependência externa. É a pasta de saída do
  Cloudflare Pages; cada push na branch de produção dispara o build.

## Fontes e licenças, série a série

Licenças conferidas nos metadados primários (CKAN) em 17/12/2026. Todas
**ODbL**; os JSON publicados carregam fonte, link, licença e atribuição, e a
base derivada fica sob ODbL, sem trava técnica. Série sem metadado de licença
confirmado não entra.

| Dado | Conjunto oficial | Licença |
|---|---|---|
| SGS 432 — Meta Selic definida pelo Copom | https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom | ODbL |
| SGS 1178 — Selic anualizada base 252 | https://dadosabertos.bcb.gov.br/dataset/1178-taxa-de-juros---selic-anualizada-base-252 | ODbL |
| SGS 24364 — IBC-Br com ajuste sazonal | https://dadosabertos.bcb.gov.br/dataset/24364-indice-de-atividade-economica-do-banco-central-ibc-br---com-ajuste-sazonal | ODbL |
| SGS 4513 — Dívida líquida do setor público (% PIB) | https://dadosabertos.bcb.gov.br/dataset/4513-divida-liquida-do-setor-publico--pib---total---setor-publico-consolidado | ODbL |
| SGS 13621 — Reservas internacionais, caixa, diária | https://dadosabertos.bcb.gov.br/dataset/13621-reservas-internacionais---conceito-caixa---total---diaria | ODbL |
| Focus — Expectativas de Mercado (IPCA, Selic, Câmbio, PIB Total) | https://dadosabertos.bcb.gov.br/dataset/expectativas-mercado | ODbL |
| PTAX — dólar comercial, cotações diárias | https://dadosabertos.bcb.gov.br/dataset/dolar-americano-usd-todos-os-boletins-diarios | ODbL |
| Tesouro Direto — taxas dos títulos ofertados | https://www.tesourotransparente.gov.br/ckan/dataset/taxas-dos-titulos-ofertados-pelo-tesouro-direto | ODbL |

Fora, de propósito: B3/Ibovespa (coleta automatizada vedada), Yahoo Finance,
Fundamentus, IBGE (licença por conjunto não localizada), portais imobiliários,
ofertas de instituições, dados pessoais e material de cursos de terceiros.
Tributação das calculadoras: Lei nº 11.033/2004, art. 1º, e Decreto
nº 6.306/2007, art. 32 e anexo, com as premissas na tela.

## Testar localmente

```sh
python3 -m unittest discover -s tests -v
node --test tests/calculadoras.test.mjs
python3 scripts/coletar.py          # coleta de verdade, poucas chamadas
python3 -m http.server 8000 -d site # abrir http://localhost:8000
```

## Ligação que depende do dono das contas

Os nomes exatos de telas e botões mudam; o que segue é a sequência, sem
prometer tela não verificada.

1. Criar as contas do GitHub e da Cloudflare, com verificação em duas etapas,
   sem cartão no início.
2. Criar um repositório **privado** no GitHub e enviar este conteúdo para a
   branch principal. Conferir em Actions que o workflow "Atualizar dados
   oficiais" existe e rodar uma vez pelo disparo manual.
3. Na Cloudflare, criar um projeto de Pages conectado ao GitHub, autorizando
   só esse repositório se a tela permitir escopo restrito.
4. Configurar o projeto sem comando de build (site já é estático) e com pasta
   de saída `site`. Sem domínio próprio no início: usar o subdomínio gratuito.
5. Conferir o primeiro deploy, as datas de cada seção e, no dia útil seguinte,
   que o cron commitou e a Cloudflare republicou sozinha.
6. Antes de monetizar ou coletar qualquer pagamento, reler os termos
   específicos vigentes da Cloudflare e do GitHub; checkout não entra no site
   gratuito.

Revisão mensal sugerida: minutos de Actions, builds da Cloudflare, tamanho do
repositório, termos das fontes e licenças por série.
