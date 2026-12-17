// Mostra os JSON gerados por scripts/coletar.py. Nada é calculado como
// "sinal" ou ranking: são os números oficiais, com data, fonte e atraso.
const fmt = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });
const fmt4 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const dataBR = (iso) => iso ? iso.slice(0, 10).split("-").reverse().join("/") : "—";
const horaBR = (iso) => iso ? `${dataBR(iso)} às ${iso.slice(11, 16)}` : "—";
const selo = (s) => `<span class="selo ${esc(s)}">${esc(s)}</span>`;

const EXPLICACOES = {
  "selic-meta": "A taxa básica de juros que o Copom define. Ela influencia o custo do crédito e o rendimento de aplicações ligadas à Selic.",
  "selic-efetiva": "A Selic que de fato aconteceu nas operações de um dia entre bancos, anualizada. Fica um pouco abaixo da meta.",
  "ibc-br": "Uma prévia mensal do ritmo da economia feita pelo Banco Central. Não é o PIB, e o número pode ser revisto.",
  "divida-liquida": "Quanto o setor público deve, já descontado o que ele tem, em comparação com o tamanho da economia.",
  "reservas": "O colchão em moeda estrangeira do Brasil. Ajuda o país a atravessar crises sem faltar dólar.",
};

function grafico(pontos, campo = "valor") {
  const vs = pontos.map((p) => p[campo]);
  if (vs.length < 2) return "";
  const [min, max] = [Math.min(...vs), Math.max(...vs)];
  const faixa = max - min || 1;
  const linha = vs.map((v, i) =>
    `${(i / (vs.length - 1)) * 300},${58 - ((v - min) / faixa) * 52}`).join(" ");
  return `<svg class="grafico" viewBox="0 0 300 64" role="img"
    aria-label="Gráfico do histórico, de ${esc(dataBR(pontos[0].data))} a ${esc(dataBR(pontos.at(-1).data))}">
    <polyline points="${linha}" fill="none" stroke="#146c43" stroke-width="2"/></svg>`;
}

async function pegar(nome) {
  const r = await fetch(`dados/${nome}`);
  if (!r.ok) throw new Error(nome);
  return r.json();
}

function rodapeFonte(d) {
  return `<p class="meta">Fonte: <a href="${esc(d.fonte_url)}">${esc(d.fonte)}</a> ·
    coletado em ${esc(horaBR(d.coletado_em))} (horário de Brasília) ·
    licença <a href="${esc(d.licenca_url)}">ODbL</a>${d.ultima_falha
      ? ` · <strong>a coleta mais recente falhou; os números são o último dado bom</strong>` : ""}</p>`;
}

async function indicadores() {
  const el = document.getElementById("indicadores");
  if (!el) return;
  const d = await pegar("indicadores.json");
  el.innerHTML = d.series.map((s) => `
    <article class="cartao">
      <h3>${esc(s.nome)}</h3>
      <div class="numero">${fmt.format(s.valor)} <span class="unidade">${esc(s.unidade)}</span></div>
      ${grafico(s.historico)}
      <p>${esc(EXPLICACOES[s.chave] ?? "")}</p>
      <p class="meta">${selo(s.status)} referência ${esc(dataBR(s.data_referencia))} ·
        série ${s.codigo_sgs} do BCB, cadência ${esc(s.cadencia)}</p>
    </article>`).join("") + rodapeFonte(d);
}

async function dolar() {
  const el = document.getElementById("dolar");
  if (!el) return;
  const d = await pegar("dolar.json");
  const u = d.historico.at(-1);
  el.innerHTML = `
    <article class="cartao">
      <h3>Dólar PTAX (venda)</h3>
      <div class="numero">R$ ${fmt4.format(u.venda)}</div>
      <p class="meta">compra R$ ${fmt4.format(u.compra)}</p>
      ${grafico(d.historico, "venda")}
      <p>A PTAX é a taxa de referência que o Banco Central calcula a partir das
      cotações do mercado. Não é a cotação da casa de câmbio nem do cartão.</p>
      <p class="meta">${selo(d.status)} referência ${esc(dataBR(d.data_referencia))}</p>
    </article>` + rodapeFonte(d);
}

async function focus() {
  const el = document.getElementById("focus");
  if (!el) return;
  const d = await pegar("focus.json");
  el.innerHTML = `<p>${esc(d.aviso)} Coleta de ${esc(dataBR(d.data_referencia))}. ${selo(d.status)}</p>` +
    d.grupos.map((g) => `
    <div class="rolagem"><table>
      <caption>Mediana das projeções — ${esc(g.indicador)}</caption>
      <thead><tr><th>Ano</th><th>Mediana</th><th>Média</th><th>Respondentes</th></tr></thead>
      <tbody>${g.anos.map((a) => `<tr><td>${esc(a.ano_referencia)}</td>
        <td>${fmt.format(a.mediana)}</td><td>${fmt.format(a.media)}</td>
        <td>${esc(a.respondentes ?? "—")}</td></tr>`).join("")}</tbody>
    </table></div>`).join("") + rodapeFonte(d);
}

async function tesouro() {
  const el = document.getElementById("tesouro");
  if (!el) return;
  const d = await pegar("tesouro.json");
  const dinheiro = (v) => v == null ? "—" : v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  el.innerHTML = `<p>${esc(d.aviso)} Data-base ${esc(dataBR(d.data_referencia))}. ${selo(d.status)}</p>
    <div class="rolagem"><table>
    <caption>Títulos do Tesouro Direto na data-base, em ordem de tipo e vencimento</caption>
    <thead><tr><th>Título</th><th>Vencimento</th><th>Taxa de compra (% a.a.)</th>
      <th>Taxa de venda (% a.a.)</th><th>Preço de compra</th><th>Preço de venda</th></tr></thead>
    <tbody>${d.titulos.map((t) => `<tr><td>${esc(t.titulo)}</td><td>${esc(dataBR(t.vencimento))}</td>
      <td>${t.taxa_compra == null ? "—" : fmt.format(t.taxa_compra)}</td>
      <td>${t.taxa_venda == null ? "—" : fmt.format(t.taxa_venda)}</td>
      <td>${dinheiro(t.pu_compra)}</td><td>${dinheiro(t.pu_venda)}</td></tr>`).join("")}</tbody>
    </table></div>` + rodapeFonte(d);
}

for (const f of [indicadores, dolar, focus, tesouro]) {
  f().catch(() => {
    const id = { indicadores: "indicadores", dolar: "dolar", focus: "focus", tesouro: "tesouro" }[f.name];
    const el = document.getElementById(id);
    if (el) el.innerHTML = `<p class="aviso">Esta seção está indisponível agora. Nenhum número antigo é mostrado como se fosse novo.</p>`;
  });
}
