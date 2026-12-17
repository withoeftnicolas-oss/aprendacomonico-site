import io
import json
import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import coletar  # noqa: E402


class TestSGS(unittest.TestCase):
    def test_descarta_futuro_e_ordena(self):
        bruto = json.dumps([
            {"data": "16/12/2026", "valor": "13.65"},
            {"data": "15/12/2026", "valor": "13.65"},
            {"data": "27/01/2027", "valor": "13.75"},
        ]).encode()
        pontos = coletar.parse_sgs(bruto, (0, 60), date(2026, 12, 17))
        self.assertEqual([p["data"] for p in pontos], ["2026-12-15", "2026-12-16"])

    def test_valor_fora_da_faixa_falha(self):
        bruto = json.dumps([{"data": "16/12/2026", "valor": "9999"}]).encode()
        with self.assertRaises(ValueError):
            coletar.parse_sgs(bruto, (0, 60), date(2026, 12, 17))

    def test_vazio_falha(self):
        with self.assertRaises(ValueError):
            coletar.parse_sgs(b"[]", (0, 60), date(2026, 12, 17))


class TestPTAXFocus(unittest.TestCase):
    def test_ptax(self):
        bruto = json.dumps({"value": [
            {"cotacaoCompra": 5.7685, "cotacaoVenda": 5.7691,
             "dataHoraCotacao": "2026-12-16 13:02:24.8"}]}).encode()
        self.assertEqual(coletar.parse_ptax(bruto)[0]["venda"], 5.7691)

    def test_focus_so_ultima_data_e_base_zero(self):
        linha = lambda data, ano, base: {  # noqa: E731
            "Indicador": "IPCA", "Data": data, "DataReferencia": ano,
            "Media": 5.1, "Mediana": 5.2, "numeroRespondentes": 100,
            "baseCalculo": base}
        bruto = json.dumps({"value": [linha("2026-12-04", "2027", 0),
                                      linha("2026-12-11", "2027", 0),
                                      linha("2026-12-11", "2027", 1)]}).encode()
        anos = coletar.parse_focus(bruto)
        self.assertEqual(len(anos), 1)
        self.assertEqual(anos[0]["data"], "2026-12-11")


class TestTesouro(unittest.TestCase):
    CSV = (
        "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;"
        "PU Compra Manha;PU Venda Manha;PU Base Manha\n"
        "Tesouro Selic;01/03/2029;15/12/2026;0,05;0,06;20500,00;20490,00;20490,00\n"
        + "".join(
            f"Tesouro Prefixado;01/01/{2030 + i};16/12/2026;13,5{i};13,6{i};"
            f"600,00;598,00;598,00\n" for i in range(6))
    )

    def test_so_data_base_mais_recente_sem_ranking(self):
        ref, titulos = coletar.parse_tesouro(io.StringIO(self.CSV))
        self.assertEqual(ref, date(2026, 12, 16))
        self.assertEqual(len(titulos), 6)
        self.assertEqual(titulos[0]["vencimento"], "2030-01-01")
        self.assertEqual(titulos[0]["taxa_compra"], 13.50)

    def test_colunas_mudaram_falha(self):
        with self.assertRaises(ValueError):
            coletar.parse_tesouro(io.StringIO("a;b\n1;2\n"))


class TestStatus(unittest.TestCase):
    def test_atraso(self):
        coleta = datetime(2026, 12, 17, 19, 17, tzinfo=coletar.FUSO)
        self.assertEqual(coletar.status_por_atraso(date(2026, 12, 16), coleta, 4),
                         ("atualizado", 1))
        self.assertEqual(coletar.status_por_atraso(date(2026, 11, 1), coleta, 4)[0],
                         "atrasado")

    def test_so_fontes_liberadas(self):
        import re
        fonte = Path(coletar.__file__).read_text(encoding="utf-8").lower()
        urls = " ".join(re.findall(r"https?://[^\s\"']+", fonte))
        for proibido in ("b3.com.br", "yahoo", "fundamentus", "ibge.gov.br",
                         "chavesnamao"):
            self.assertNotIn(proibido, urls)


if __name__ == "__main__":
    unittest.main()
