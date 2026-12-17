#!/usr/bin/env python3
"""Coleta os dados públicos da v1: Banco Central (séries ODbL conferidas) e
Tesouro Transparente (ODbL). Só biblioteca padrão.

Regras que este script obedece:
- nenhuma fonte fora do registro LICENCAS abaixo (nada de B3, Yahoo,
  Fundamentus, IBGE ou portais de imóveis);
- poucas chamadas, cliente identificado, backoff curto em erro de rede/5xx
  e PARADA imediata em 429/403 (limite ou bloqueio nunca é contornado);
- fonte que falha não apaga o último dado bom: a seção mantém os números
  antigos, com status e horário da falha rotulados;
- nenhum número é inventado nem reaproveitado como se fosse novo: cada JSON
  carrega data de referência, horário real da coleta (America/Sao_Paulo),
  fonte, link e licença.
"""
from __future__ import annotations

import csv
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

FUSO = ZoneInfo("America/Sao_Paulo")
RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "site" / "dados"
USER_AGENT = (
    "AprendaComNico-site-educacional/0.1 "
    "(coleta diaria de dados abertos oficiais; contato pelo repositorio)"
)
ODBL = {
    "licenca": "ODbL 1.0 (Open Data Commons Open Database License)",
    "licenca_url": "https://opendatacommons.org/licenses/odbl/1-0/",
    "atribuicao": (
        "Dados originais da fonte indicada, sob ODbL. Esta base derivada "
        "também é oferecida sob ODbL, sem trava técnica."
    ),
}

# Licenças conferidas nos metadados primários (CKAN) em 17/12/2026.
# Série sem metadado de licença confirmado NÃO entra aqui.
LICENCAS = {
    "sgs-432": "https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom",
    "sgs-1178": "https://dadosabertos.bcb.gov.br/dataset/1178-taxa-de-juros---selic-anualizada-base-252",
    "sgs-24364": "https://dadosabertos.bcb.gov.br/dataset/24364-indice-de-atividade-economica-do-banco-central-ibc-br---com-ajuste-sazonal",
    "sgs-4513": "https://dadosabertos.bcb.gov.br/dataset/4513-divida-liquida-do-setor-publico--pib---total---setor-publico-consolidado",
    "sgs-13621": "https://dadosabertos.bcb.gov.br/dataset/13621-reservas-internacionais---conceito-caixa---total---diaria",
    "focus": "https://dadosabertos.bcb.gov.br/dataset/expectativas-mercado",
    "ptax": "https://dadosabertos.bcb.gov.br/dataset/dolar-americano-usd-todos-os-boletins-diarios",
    "tesouro": "https://www.tesourotransparente.gov.br/ckan/dataset/taxas-dos-titulos-ofertados-pelo-tesouro-direto",
}

SERIES_SGS = [
    # codigo, chave, nome, unidade, cadencia, dias de historico, atraso ok (dias), faixa
    (432, "selic-meta", "Meta Selic definida pelo Copom", "% ao ano", "diária", 1095, 4, (0, 60)),
    (1178, "selic-efetiva", "Selic anualizada (base 252)", "% ao ano", "diária", 1095, 4, (0, 60)),
    (24364, "ibc-br", "IBC-Br com ajuste sazonal", "índice", "mensal", 1825, 90, (20, 300)),
    (4513, "divida-liquida", "Dívida líquida do setor público", "% do PIB", "mensal", 1825, 90, (-20, 150)),
    (13621, "reservas", "Reservas internacionais (caixa)", "US$ milhões", "diária", 1095, 7, (1000, 2000000)),
]

FOCUS_INDICADORES = ["IPCA", "Selic", "Câmbio", "PIB Total"]

TESOURO_CSV = (
    "https://www.tesourotransparente.gov.br/ckan/dataset/"
    "df56aa42-484a-4a59-8184-7676580c81e3/resource/"
    "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/precotaxatesourodireto.csv"
)


class Bloqueio(RuntimeError):
    """429/403: parar, nunca insistir nem contornar."""


def _q(params: dict) -> str:
    # O OData do BCB recusa "+" como espaço; usar %20.
    return urllib.parse.urlencode(params, quote_via=urllib.parse.quote)


def agora() -> datetime:
    return datetime.now(FUSO)


def buscar(url: str, tentativas: int = 3) -> bytes:
    ultimo = None
    for i in range(tentativas):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 403):
                raise Bloqueio(f"HTTP {e.code} em {url.split('?')[0]} — coleta interrompida") from e
            if e.code < 500:
                raise
            ultimo = e
        except (urllib.error.URLError, TimeoutError) as e:
            ultimo = e
        if i < tentativas - 1:
            time.sleep(2 ** (i + 1))  # backoff: 2s, 4s
    raise RuntimeError(f"falha após {tentativas} tentativas: {ultimo}")


def status_por_atraso(referencia: date, coleta: datetime, atraso_ok: int) -> tuple[str, int]:
    dias = (coleta.date() - referencia).days
    return ("atualizado" if dias <= atraso_ok else "atrasado"), dias


def parse_sgs(bruto: bytes, faixa: tuple[float, float], hoje: date) -> list[dict]:
    """Valida a resposta do SGS. Datas futuras (a meta Selic vem projetada
    até a próxima reunião) são descartadas: o site mostra o que já vale."""
    linhas = json.loads(bruto.decode("utf-8"))
    if not isinstance(linhas, list) or not linhas:
        raise ValueError("SGS devolveu lista vazia ou formato inesperado")
    pontos = {}
    for linha in linhas:
        d = datetime.strptime(linha["data"], "%d/%m/%Y").date()
        if d > hoje:
            continue
        v = float(linha["valor"])
        if not (faixa[0] <= v <= faixa[1]):
            raise ValueError(f"valor fora da faixa esperada {faixa}: {v} em {d}")
        pontos[d] = v
    if not pontos:
        raise ValueError("SGS sem nenhum ponto até hoje")
    return [{"data": d.isoformat(), "valor": pontos[d]} for d in sorted(pontos)]


def coletar_sgs(coleta: datetime) -> dict:
    series = []
    for codigo, chave, nome, unidade, cadencia, dias, atraso_ok, faixa in SERIES_SGS:
        inicio = coleta.date() - timedelta(days=dias)
        q = _q({
            "formato": "json",
            "dataInicial": inicio.strftime("%d/%m/%Y"),
            "dataFinal": coleta.date().strftime("%d/%m/%Y"),
        })
        url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?{q}"
        pontos = parse_sgs(buscar(url), faixa, coleta.date())
        ref = date.fromisoformat(pontos[-1]["data"])
        status, atraso = status_por_atraso(ref, coleta, atraso_ok)
        series.append({
            "chave": chave, "codigo_sgs": codigo, "nome": nome, "unidade": unidade,
            "cadencia": cadencia, "data_referencia": ref.isoformat(),
            "valor": pontos[-1]["valor"], "status": status,
            "atraso_dias": atraso, "metadado_licenca": LICENCAS[f"sgs-{codigo}"],
            "historico": pontos,
        })
        time.sleep(0.5)
    return {
        "secao": "indicadores-bcb", "fonte": "Banco Central do Brasil — SGS (dados abertos)",
        "fonte_url": "https://dadosabertos.bcb.gov.br/", **ODBL,
        "coletado_em": coleta.isoformat(timespec="seconds"),
        "status": "atualizado" if all(s["status"] == "atualizado" for s in series) else "atrasado",
        "series": series,
    }


def parse_ptax(bruto: bytes) -> list[dict]:
    linhas = json.loads(bruto.decode("utf-8")).get("value", [])
    pontos = {}
    for l in linhas:
        d = l["dataHoraCotacao"][:10]
        compra, venda = float(l["cotacaoCompra"]), float(l["cotacaoVenda"])
        if not (0.5 < compra < 20 and 0.5 < venda < 20):
            raise ValueError(f"PTAX fora de faixa: {compra}/{venda} em {d}")
        pontos[d] = {"data": d, "compra": compra, "venda": venda}
    if not pontos:
        raise ValueError("PTAX sem cotações no período")
    return [pontos[d] for d in sorted(pontos)]


def coletar_ptax(coleta: datetime) -> dict:
    inicio = coleta.date() - timedelta(days=365)
    q = _q({
        "@dataInicial": f"'{inicio.strftime('%m-%d-%Y')}'",
        "@dataFinalCotacao": f"'{coleta.date().strftime('%m-%d-%Y')}'",
        "$format": "json", "$top": "500",
    })
    url = ("https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
           "CotacaoDolarPeriodo(dataInicial=@dataInicial,"
           f"dataFinalCotacao=@dataFinalCotacao)?{q}")
    pontos = parse_ptax(buscar(url))
    ref = date.fromisoformat(pontos[-1]["data"])
    status, atraso = status_por_atraso(ref, coleta, 4)
    return {
        "secao": "dolar-ptax", "fonte": "Banco Central do Brasil — PTAX (dados abertos)",
        "fonte_url": LICENCAS["ptax"], **ODBL,
        "coletado_em": coleta.isoformat(timespec="seconds"),
        "data_referencia": ref.isoformat(), "status": status, "atraso_dias": atraso,
        "unidade": "R$ por US$ 1", "historico": pontos,
    }


def parse_focus(bruto: bytes) -> list[dict]:
    linhas = [l for l in json.loads(bruto.decode("utf-8")).get("value", [])
              if l.get("baseCalculo") == 0]
    if not linhas:
        raise ValueError("Focus sem linhas")
    ultima = max(l["Data"] for l in linhas)
    atuais = [l for l in linhas if l["Data"] == ultima]
    return sorted(
        ({"indicador": l["Indicador"], "ano_referencia": l["DataReferencia"],
          "mediana": float(l["Mediana"]), "media": float(l["Media"]),
          "respondentes": l.get("numeroRespondentes"), "data": l["Data"]}
         for l in atuais),
        key=lambda x: x["ano_referencia"],
    )


def coletar_focus(coleta: datetime) -> dict:
    grupos = []
    for indicador in FOCUS_INDICADORES:
        q = _q({
            "$top": "40", "$orderby": "Data desc", "$format": "json",
            "$filter": f"Indicador eq '{indicador}'",
        })
        url = ("https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/"
               f"odata/ExpectativasMercadoAnuais?{q}")
        grupos.append({"indicador": indicador, "anos": parse_focus(buscar(url))})
        time.sleep(0.5)
    ref = max(date.fromisoformat(a["data"]) for g in grupos for a in g["anos"])
    status, atraso = status_por_atraso(ref, coleta, 10)
    return {
        "secao": "focus",
        "fonte": "Banco Central do Brasil — Expectativas de Mercado / Focus (dados abertos)",
        "fonte_url": LICENCAS["focus"], **ODBL,
        "coletado_em": coleta.isoformat(timespec="seconds"),
        "data_referencia": ref.isoformat(), "status": status, "atraso_dias": atraso,
        "aviso": "Medianas das projeções de instituições consultadas pelo BCB. "
                 "Projeção não é fato nem garantia.",
        "grupos": grupos,
    }


def _num_br(texto: str) -> float | None:
    texto = (texto or "").strip()
    return float(texto.replace(".", "").replace(",", ".")) if texto else None


def parse_tesouro(texto: io.TextIOBase) -> tuple[date, list[dict]]:
    """Lê o CSV oficial inteiro e guarda só a data-base mais recente.
    Ordenação por tipo e vencimento — nunca por taxa (isso viraria ranking)."""
    leitor = csv.DictReader(texto, delimiter=";")
    esperadas = {"Tipo Titulo", "Data Vencimento", "Data Base", "Taxa Compra Manha",
                 "Taxa Venda Manha", "PU Compra Manha", "PU Venda Manha"}
    if not esperadas.issubset(set(leitor.fieldnames or [])):
        raise ValueError(f"colunas do CSV do Tesouro mudaram: {leitor.fieldnames}")
    melhor: date | None = None
    linhas: list[dict] = []
    for l in leitor:
        base = datetime.strptime(l["Data Base"], "%d/%m/%Y").date()
        if melhor is None or base > melhor:
            melhor, linhas = base, []
        if base == melhor:
            linhas.append({
                "titulo": l["Tipo Titulo"].strip(),
                "vencimento": datetime.strptime(l["Data Vencimento"], "%d/%m/%Y").date().isoformat(),
                "taxa_compra": _num_br(l["Taxa Compra Manha"]),
                "taxa_venda": _num_br(l["Taxa Venda Manha"]),
                "pu_compra": _num_br(l["PU Compra Manha"]),
                "pu_venda": _num_br(l["PU Venda Manha"]),
            })
    if melhor is None or len(linhas) < 5:
        raise ValueError(f"Tesouro: só {len(linhas)} títulos na data-base mais recente")
    linhas.sort(key=lambda x: (x["titulo"], x["vencimento"]))
    return melhor, linhas


def coletar_tesouro(coleta: datetime) -> dict:
    bruto = buscar(TESOURO_CSV)
    ref, titulos = parse_tesouro(io.StringIO(bruto.decode("utf-8-sig")))
    status, atraso = status_por_atraso(ref, coleta, 4)
    return {
        "secao": "tesouro-direto",
        "fonte": "Tesouro Transparente — Taxas dos Títulos Ofertados pelo Tesouro Direto",
        "fonte_url": LICENCAS["tesouro"], **ODBL,
        "coletado_em": coleta.isoformat(timespec="seconds"),
        "data_referencia": ref.isoformat(), "status": status, "atraso_dias": atraso,
        "aviso": "Taxas e preços oficiais da manhã da data-base, como publicados. "
                 "Não é cotação ao vivo e nenhum título é destacado como melhor.",
        "titulos": titulos,
    }


SECOES = {
    "indicadores.json": coletar_sgs,
    "dolar.json": coletar_ptax,
    "focus.json": coletar_focus,
    "tesouro.json": coletar_tesouro,
}


def gravar(caminho: Path, conteudo: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(json.dumps(conteudo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(caminho)


def main() -> int:
    coleta = agora()
    meta = {"coletado_em": coleta.isoformat(timespec="seconds"), "secoes": {}}
    falhas = 0
    for arquivo, funcao in SECOES.items():
        caminho = DADOS / arquivo
        try:
            conteudo = funcao(coleta)
            gravar(caminho, conteudo)
            meta["secoes"][arquivo] = {
                "status": conteudo["status"],
                "data_referencia": conteudo.get("data_referencia")
                or max(s["data_referencia"] for s in conteudo.get("series", [])),
            }
            print(f"ok  {arquivo}: {conteudo['status']}")
        except Exception as e:  # mantém o último dado bom, rotulado
            falhas += 1
            print(f"FALHA {arquivo}: {e}", file=sys.stderr)
            if caminho.exists():
                antigo = json.loads(caminho.read_text(encoding="utf-8"))
                antigo["status"] = "indisponivel"
                antigo["ultima_falha"] = {
                    "em": coleta.isoformat(timespec="seconds"), "motivo": str(e)[:300],
                    "nota": "números abaixo são o último dado bom, da data de referência indicada",
                }
                gravar(caminho, antigo)
                meta["secoes"][arquivo] = {"status": "indisponivel",
                                           "data_referencia": antigo.get("data_referencia")}
            else:
                meta["secoes"][arquivo] = {"status": "indisponivel", "data_referencia": None}
    gravar(DADOS / "meta.json", meta)
    # Falha parcial não derruba o site; falha total avisa no Actions.
    return 1 if falhas == len(SECOES) else 0


if __name__ == "__main__":
    raise SystemExit(main())
