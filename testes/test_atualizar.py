# -*- coding: utf-8 -*-
"""
Testes do atualizar_ipca.py (so biblioteca padrao, sem rede).

    python -m unittest discover -s testes -v

Rodam sobre copias temporarias da planilha, do modelo.html e do script; nada
no repositorio e alterado. Os dados de teste sao montados a partir da propria
planilha (ultimos 24 meses) mais dois meses ficticios, entao continuam validos
conforme a serie cresce. A rede e simulada trocando baixar_json/hoje_utc.
"""
import contextlib
import http.client
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ODS = "Desvalorização_Real_Gráfico.ods"

spec = importlib.util.spec_from_file_location("atualizar_ipca", os.path.join(RAIZ, "atualizar_ipca.py"))
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
A.NO_ACTIONS = False            # testes nao geram anotacoes no Actions


def serie_planilha():
    return A.ler_serie(os.path.join(RAIZ, ODS))


def mes_mais(cod, k):
    a, m = A.mes_menos(cod // 100, cod % 100, -k)
    return a * 100 + m


def registros_sgs(serie, novos=(0.30, 0.50)):
    """Ultimos 24 meses da planilha (variacao implicita) + meses novos, formato SGS."""
    reg = []
    for i in range(len(serie) - 24, len(serie)):
        c, v = serie[i][0], round((serie[i][1] / serie[i - 1][1] - 1) * 100, 2)
        reg.append({"data": f"01/{c % 100:02d}/{c // 100}", "valor": f"{v:.2f}"})
    ult = serie[-1][0]
    for k, v in enumerate(novos, 1):
        c = mes_mais(ult, k)
        reg.append({"data": f"01/{c % 100:02d}/{c // 100}", "valor": f"{v:.2f}"})
    return reg


def formato_ibge(reg):
    return [{"resultados": [{"series": [{"serie": {
        r["data"][6:] + r["data"][3:5]: r["valor"] for r in reg}}]}]}]


ORIG_VERIFICAR_ODS = A.verificar_ods


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="ipca_teste_")
        for nome in (ODS, "modelo.html", "atualizar_ipca.py"):
            shutil.copy(os.path.join(RAIZ, nome), self.dir)
        self.ods = os.path.join(self.dir, ODS)
        self.serie = serie_planilha()
        self.reg = registros_sgs(self.serie)
        self._orig = (A.baixar_json, A.hoje_utc)
        ult = self.serie[-1][0]
        A.hoje_utc = lambda: (ult // 100, ult % 100, 1)   # "hoje" sem atraso

    def tearDown(self):
        A.baixar_json, A.hoje_utc = self._orig
        shutil.rmtree(self.dir, ignore_errors=True)

    def json(self, nome, dados):
        caminho = os.path.join(self.dir, nome)
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(dados, fh)
        return caminho

    def cli(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
        r = subprocess.run([sys.executable, "-I", "atualizar_ipca.py", *args], cwd=self.dir,
                           capture_output=True, text=True, env=env)
        return r.returncode, r.stdout + r.stderr

    def bytes_ods(self):
        with open(self.ods, "rb") as fh:
            return fh.read()

    def em_processo(self, funcao, *args):
        """Roda uma funcao do script e devolve (codigo_de_saida, texto impresso)."""
        out = io.StringIO()
        codigo = 0
        with contextlib.redirect_stdout(out):
            try:
                funcao(*args)
            except SystemExit as e:
                codigo = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
                print(e.code)
        return codigo, out.getvalue()


class TestDatasBCB(unittest.TestCase):
    def test_data_precisa_ser_dia_01_valido(self):
        self.assertEqual(A.ler_bcb([{"data": "01/09/2026", "valor": "0.48"}]), [(2026, 9, 0.48)])
        for data in ("99/09/2026", "00/09/2026", "31/02/2026", "15/09/2026",
                     "01/13/2026", "1/9/2026", "2026-09-01", None):
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    A.ler_bcb([{"data": data, "valor": "0.48"}])


class RespostaFalsa(io.BytesIO):
    """Resposta HTTP simulada; com `erro`, a leitura do corpo falha no meio."""
    def __init__(self, corpo=b"", erro=None):
        super().__init__(corpo)
        self.erro = erro

    def read(self, *args):
        if self.erro:
            raise self.erro
        return super().read(*args)


class TestBaixarJson(unittest.TestCase):
    """baixar_json de verdade, com urlopen simulado."""
    def baixar(self, *respostas):
        """Cada resposta e uma excecao (falha ao conectar) ou uma RespostaFalsa.
        Devolve (resultado ou FalhaDownload, numero de tentativas)."""
        fila, original = list(respostas), A.urllib.request.urlopen

        def falso(req, timeout=None):
            r = fila.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        A.urllib.request.urlopen = falso
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    resultado = A.baixar_json("https://exemplo.invalid/", espera=0)
                except A.FalhaDownload as e:
                    resultado = e
        finally:
            A.urllib.request.urlopen = original
        return resultado, len(respostas) - len(fila)

    def test_resposta_valida(self):
        self.assertEqual(self.baixar(RespostaFalsa(b"[1]")), ([1], 1))

    def test_falhas_de_rede_viram_falha_download(self):
        falhas = {
            "sem resposta": lambda: http.client.RemoteDisconnected("fechou"),
            "conexao recusada": lambda: A.urllib.error.URLError("recusada"),
            "corpo cortado": lambda: RespostaFalsa(erro=http.client.IncompleteRead(b"[", 9)),
            "conexao caiu na leitura": lambda: RespostaFalsa(erro=ConnectionResetError("caiu")),
            "tempo esgotado": lambda: RespostaFalsa(erro=TimeoutError("esgotado")),
            "nao e JSON": lambda: RespostaFalsa(b"<html>"),
        }
        for nome, falha in falhas.items():
            with self.subTest(nome):
                resultado, tentativas = self.baixar(falha(), falha())
                self.assertIsInstance(resultado, A.FalhaDownload)
                self.assertEqual(tentativas, 2)

    def test_segunda_tentativa_recupera(self):
        self.assertEqual(self.baixar(http.client.RemoteDisconnected("fechou"),
                                     RespostaFalsa(b"[1]")), ([1], 2))


class TestPlanilha(Base):
    def test_serie_basica(self):
        s = self.serie
        self.assertEqual(s[0], [A.MES_INICIAL, 915.93])
        self.assertEqual(A.lacunas([(c // 100, c % 100) for c, _ in s]), [])
        self.assertEqual(A.checar_indices(s), [])

    def test_base_reproduz_ibge(self):
        """Base jun/1994 = 857,29: julho/1994 = 6,84% e jul/1994-jun/2019 = 508,23%
        (acumulado do Plano Real divulgado pelo IBGE nos 25 anos do Real)."""
        d = dict(self.serie)
        self.assertEqual(round((d[199407] / A.BASE - 1) * 100, 2), 6.84)
        self.assertEqual(round((d[201906] / A.BASE - 1) * 100, 2), 508.23)

    def test_checar_indices_pega_problemas(self):
        ruim = [list(x) for x in self.serie]
        ruim[10][1] = float("nan")
        ruim[20][1] = ruim[19][1] * 1.5
        erros = A.checar_indices(ruim)
        self.assertTrue(any("invalido" in e for e in erros))
        self.assertTrue(any("implausivel" in e for e in erros))
        self.assertTrue(A.checar_indices(ruim[1:]))       # nao comeca em jul/1994


class TestCLI(Base):
    def test_atualizacao_normal_idempotente_e_verificada(self):
        f = self.json("normal.json", self.reg)
        cod, out = self.cli("--fonte", f, "--conferir-com", f)
        self.assertEqual(cod, 0, out)
        s = A.ler_serie(self.ods)
        self.assertEqual(len(s), len(self.serie) + 2)
        meta = zipfile.ZipFile(self.ods).read("meta.xml").decode()
        self.assertIn('IPCA_conferencia" meta:value-type="string">ok com', meta)
        antes = self.bytes_ods()
        cod, out = self.cli("--fonte", f)
        self.assertEqual(cod, 0, out)
        self.assertIn("Nada a fazer", out)
        self.assertEqual(self.bytes_ods(), antes)
        cod, out = self.cli("--verificar")
        self.assertEqual(cod, 0, out)
        with open(os.path.join(self.dir, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn(f"/*__SERIE__*/[[{A.MES_BASE},{A.BASE:g}],[{A.MES_INICIAL},915.93]", html)

    def test_entradas_invalidas_nao_gravam(self):
        sem_penultimo = self.reg[:-2] + self.reg[-1:]
        vazio = self.reg[:-2] + [dict(self.reg[-2], valor="")]
        absurdo = self.reg[:-2] + [dict(self.reg[-2], valor="48")]
        antes = self.bytes_ods()
        for nome, dados in (("lacuna", sem_penultimo), ("vazio", vazio), ("absurdo", absurdo),
                            ("so_ultimo", self.reg[-1:])):
            cod, out = self.cli("--fonte", self.json(nome + ".json", dados))
            self.assertEqual(cod, 1, f"{nome}: {out}")
            self.assertEqual(self.bytes_ods(), antes, nome)

    def test_conferencia_divergente_bloqueia(self):
        outra = [dict(r) for r in self.reg]
        outra[-1]["valor"] = "0.55"
        antes = self.bytes_ods()
        cod, out = self.cli("--fonte", self.json("a.json", self.reg),
                            "--conferir-com", self.json("b.json", outra))
        self.assertEqual(cod, 1, out)
        self.assertIn("As fontes divergem", out)
        self.assertEqual(self.bytes_ods(), antes)

    def test_verificar_detecta_pagina_desatualizada(self):
        self.assertEqual(self.cli("--so-html")[0], 0)
        caminho = os.path.join(self.dir, "index.html")
        with open(caminho, encoding="utf-8") as fh:
            html = fh.read()
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(re.sub(r",\[\d{6},[\d.]+\]\];", "];", html, count=1))
        cod, out = self.cli("--verificar")
        self.assertEqual(cod, 1, out)


    def test_verificar_com_serie_corrompida_nao_quebra(self):
        self.assertEqual(self.cli("--so-html")[0], 0)
        caminho = os.path.join(self.dir, "index.html")
        with open(caminho, encoding="utf-8") as fh:
            html = fh.read()
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(html.replace("/*__SERIE__*/[[", "/*__SERIE__*/[[x", 1))
        cod, out = self.cli("--verificar")
        self.assertEqual(cod, 1, out)
        self.assertIn("JSON invalido", out)
        self.assertNotIn("Traceback", out)

    def test_verificar_com_serie_de_formato_inesperado_nao_quebra(self):
        self.assertEqual(self.cli("--so-html")[0], 0)
        caminho = os.path.join(self.dir, "index.html")
        with open(caminho, encoding="utf-8") as fh:
            original = fh.read()
        serie = re.search(r"/\*__SERIE__\*/(\[.*?\]);", original, re.S).group(1)
        for troca in ("[1]", "{}", "[[199406]]", '[["199406", 857.29]]', "[[199406, true]]", "5"):
            with self.subTest(troca=troca):
                with open(caminho, "w", encoding="utf-8") as fh:
                    fh.write(original.replace(serie, troca, 1))
                cod, out = self.cli("--verificar")
                self.assertEqual(cod, 1, out)
                self.assertNotIn("Traceback", out)

    def test_simular_nao_grava(self):
        antes = self.bytes_ods()
        cod, out = self.cli("--simular", "--fonte", self.json("normal.json", self.reg))
        self.assertEqual(cod, 0, out)
        self.assertIn("poder de compra", out)
        self.assertEqual(self.bytes_ods(), antes)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "index.html")))

    def test_modos_incompativeis_sao_recusados(self):
        for modos in (("--simular", "--so-html"), ("--verificar", "--auditar")):
            with self.subTest(modos):
                cod, out = self.cli(*modos)
                self.assertEqual(cod, 2, out)
                self.assertIn("not allowed with", out)
                self.assertFalse(os.path.exists(os.path.join(self.dir, "index.html")))

    def test_planilha_corrompida_da_erro_claro(self):
        with zipfile.ZipFile(self.ods) as z:
            inicio = z.getinfo("content.xml").header_offset
        danificada = bytearray(self.bytes_ods())
        danificada[inicio + 200] ^= 0xFF
        for nome, dados in (("nao e zip", b"lixo"), ("danificada", bytes(danificada))):
            with open(self.ods, "wb") as fh:
                fh.write(dados)
            for modo in ("--verificar", "--auditar", "--simular"):
                with self.subTest(nome, modo=modo):
                    cod, out = self.cli(modo)
                    self.assertEqual(cod, 1, out)
                    self.assertIn("Erro ao ler ou gravar", out)
                    self.assertNotIn("Traceback", out)

    def test_planilha_sem_grafico_nao_e_atualizada(self):
        with zipfile.ZipFile(self.ods) as z:
            itens = [(i, z.read(i.filename)) for i in z.infolist()
                     if not i.filename.startswith("Object")]
        with zipfile.ZipFile(self.ods, "w") as w:
            for i, dados in itens:
                w.writestr(i, dados)
        antes = self.bytes_ods()
        cod, out = self.cli("--fonte", self.json("normal.json", self.reg), "--sem-html")
        self.assertEqual(cod, 1, out)
        self.assertIn("Grafico", out)
        self.assertEqual(self.bytes_ods(), antes)


    def test_saida_separada_sem_meses_novos(self):
        f = self.json("normal.json", self.reg)
        self.assertEqual(self.cli("--fonte", f, "--sem-html")[0], 0)
        cod, out = self.cli("--fonte", f, "-e", ODS, "-s", "copia.ods", "--html", "copia.html")
        self.assertEqual(cod, 0, out)
        self.assertIn("Nada a fazer", out)
        self.assertNotIn("Traceback", out)
        with open(self.ods, "rb") as a, open(os.path.join(self.dir, "copia.ods"), "rb") as b:
            self.assertEqual(a.read(), b.read())
        self.assertTrue(os.path.exists(os.path.join(self.dir, "copia.html")))
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith(".tmp_")], [])

    def test_copia_sem_meses_novos_e_atomica(self):
        f = self.json("normal.json", self.reg)
        self.assertEqual(self.cli("--fonte", f, "--sem-html")[0], 0)
        copia = os.path.join(self.dir, "copia.ods")
        with open(copia, "wb") as fh:
            fh.write(b"versao antiga")
        os.chmod(copia, 0o640)
        pastas, original = [], A.tempfile.mkstemp
        def espiao(*a, **k):
            pastas.append(k.get("dir")); return original(*a, **k)
        A.tempfile.mkstemp = espiao
        try:
            cod, out = self.em_processo(A.atualizar, self.ods, copia, f)
        finally:
            A.tempfile.mkstemp = original
        self.assertEqual(cod, 0, out)
        self.assertEqual(len(pastas), 1)
        self.assertTrue(os.path.samefile(pastas[0], self.dir))
        self.assertEqual(os.stat(copia).st_mode & 0o777, 0o640)
        with open(self.ods, "rb") as a, open(copia, "rb") as b:
            self.assertEqual(a.read(), b.read())

    def test_data_da_coleta_e_utc(self):
        f = self.json("normal.json", self.reg)
        A.hoje_utc = lambda: (2031, 1, 2)
        cod, out = self.em_processo(A.atualizar, self.ods, self.ods, f)
        self.assertEqual(cod, 0, out)
        self.assertEqual(A.ler_meta(self.ods).get("coleta"), "2031-01-02")

    def test_formulas_de_outra_aba_nao_interferem(self):
        outra = ('<table:table table:name="Outra"><table:table-row><table:table-cell '
                 'table:formula="of:=[.B9999]/100" office:value-type="float" office:value="1"/>'
                 '</table:table-row></table:table>')
        with zipfile.ZipFile(self.ods) as z:
            itens = [(i, z.read(i.filename)) for i in z.infolist()]
        with zipfile.ZipFile(self.ods, "w") as w:
            for i, dados in itens:
                if i.filename == "content.xml":
                    dados = dados.replace(b"</office:spreadsheet>", outra.encode() + b"</office:spreadsheet>", 1)
                w.writestr(i, dados)
        cod, out = self.cli("--fonte", self.json("normal.json", self.reg), "--sem-html")
        self.assertEqual(cod, 0, out)
        self.assertEqual(len(A.ler_serie(self.ods)), len(self.serie) + 2)

    def montar_com(self, troca):
        caminho = os.path.join(self.dir, "modelo.html")
        with open(os.path.join(RAIZ, "modelo.html"), encoding="utf-8") as fh:
            html = fh.read()
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(html.replace("/*__META__*/{};", troca, 1))
        with contextlib.redirect_stdout(io.StringIO()):
            return A.montar_html(self.serie, {"fonte": "x"}, self.dir)

    def test_marcador_meta_obrigatorio_e_valido(self):
        self.assertIsNotNone(self.montar_com("/*__META__*/{};"))
        for troca in ("{};", "/*__META__*/{", "/*__META__*/{}; /*__META__*/{};"):
            with self.subTest(troca=troca):
                self.assertIsNone(self.montar_com(troca))


    def test_gravacao_atomica_na_mesma_pasta_e_permissoes(self):
        html = os.path.join(self.dir, "index.html")
        open(html, "w").close()
        os.chmod(self.ods, 0o640); os.chmod(html, 0o640)
        pastas, original = [], A.tempfile.mkstemp
        def espiao(*a, **k):
            pastas.append(k.get("dir")); return original(*a, **k)
        A.tempfile.mkstemp = espiao
        try:
            cod, out = self.em_processo(A.atualizar, self.ods, self.ods,
                                        self.json("normal.json", self.reg))
            self.assertEqual(cod, 0, out)
            with contextlib.redirect_stdout(io.StringIO()):
                A.gerar_html(A.ler_serie(self.ods), A.ler_meta(self.ods), self.dir, html)
        finally:
            A.tempfile.mkstemp = original
        self.assertEqual(len(pastas), 2)
        self.assertTrue(all(os.path.samefile(p, self.dir) for p in pastas), pastas)
        for caminho in (self.ods, html):
            self.assertEqual(os.stat(caminho).st_mode & 0o777, 0o640, caminho)
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith(".tmp_")], [])

    def test_falha_na_conferencia_nao_deixa_temporario(self):
        A.verificar_ods = lambda *a, **k: ["falha simulada"]
        try:
            antes = self.bytes_ods()
            cod, out = self.em_processo(A.atualizar, self.ods, self.ods,
                                        self.json("normal.json", self.reg))
        finally:
            A.verificar_ods = ORIG_VERIFICAR_ODS
        self.assertEqual(cod, 1, out)
        self.assertEqual(self.bytes_ods(), antes)
        self.assertEqual([n for n in os.listdir(self.dir) if n.startswith(".tmp_")], [])


class TestOnline(Base):
    """BCB e IBGE simulados."""
    def rodar(self, bcb, ibge):
        def falso(url, tentativas=2, espera=10):
            r = bcb if "bcb.gov.br" in url else ibge
            if r is None:
                raise A.FalhaDownload("HTTP Error 503")
            return r
        A.baixar_json = falso
        return self.em_processo(A.atualizar, self.ods, self.ods)

    def conferencia(self):
        return re.findall(r'IPCA_conferencia"[^>]*>([^<]*)<',
                          zipfile.ZipFile(self.ods).read("meta.xml").decode())

    def test_fontes_iguais(self):
        cod, out = self.rodar(self.reg, formato_ibge(self.reg))
        self.assertEqual(cod, 0, out)
        self.assertEqual(self.conferencia(), ["ok com IBGE (tabela 1737)"])

    def test_ibge_diverge(self):
        outra = [dict(r) for r in self.reg]
        outra[-1]["valor"] = "0.55"
        cod, out = self.rodar(self.reg, formato_ibge(outra))
        self.assertEqual(cod, 1, out)
        self.assertEqual(len(A.ler_serie(self.ods)), len(self.serie))

    def test_ibge_fora(self):
        cod, out = self.rodar(self.reg, None)
        self.assertEqual(cod, 0, out)
        self.assertEqual(self.conferencia(), ["sem conferencia (IBGE (tabela 1737) indisponivel)"])

    def test_bcb_fora_usa_reserva(self):
        cod, out = self.rodar(None, formato_ibge(self.reg))
        self.assertEqual(cod, 0, out)
        self.assertIn("Usada a reserva", out)
        self.assertEqual(len(A.ler_serie(self.ods)), len(self.serie) + 2)

    def test_bcb_atrasado_em_relacao_ao_ibge(self):
        cod, out = self.rodar(self.reg[:-2], formato_ibge(self.reg))
        self.assertEqual(cod, 0, out)
        self.assertIn("possivelmente desatualizada", out)
        self.assertIn("Nada a fazer", out)

    def test_serie_atrasada(self):
        ult = self.serie[-1][0]
        a, m = A.mes_menos(ult // 100, ult % 100, -6)
        A.hoje_utc = lambda: (a, m, 20)
        cod, out = self.rodar(self.reg, formato_ibge(self.reg))
        self.assertEqual(cod, 0, out)
        self.assertIn("Serie atrasada", out)

    def test_divergencia_em_mes_antigo_so_avisa(self):
        outra = [dict(r) for r in self.reg]
        outra[3]["valor"] = f"{float(outra[3]['valor']) + 0.01:.2f}"
        cod, out = self.rodar(self.reg, formato_ibge(outra))
        self.assertEqual(cod, 0, out)
        self.assertIn("divergem em meses ja gravados", out)


class TestConferenciaODS(Base):
    def test_verificar_ods_pega_expectativa_errada(self):
        f = self.json("normal.json", self.reg)
        self.assertEqual(self.cli("--fonte", f, "--sem-html")[0], 0)
        with zipfile.ZipFile(os.path.join(RAIZ, ODS)) as z:
            antes = A.contagens({n: z.read(n) for n in z.namelist()}, "Object 1/content.xml")
        s = A.ler_serie(self.ods)
        ultima = A.PRIMEIRA_LINHA + len(s) - 1
        self.assertEqual(A.verificar_ods(self.ods, antes, 2, tuple(s[-1]), ultima,
                                         "Object 1/content.xml"), [])
        self.assertTrue(A.verificar_ods(self.ods, antes, 3, tuple(s[-1]), ultima + 1,
                                        "Object 1/content.xml"))

    def regravar(self, nome, sem=(), trocar=None):
        """Copia o .ods omitindo ou trocando entradas; devolve o caminho."""
        destino = os.path.join(self.dir, nome + ".ods")
        with zipfile.ZipFile(self.ods) as z, zipfile.ZipFile(destino, "w") as w:
            for i in z.infolist():
                if i.filename in sem:
                    continue
                dados = z.read(i.filename)
                if trocar and i.filename == trocar[0]:
                    dados = trocar[1]
                w.writestr(i, dados)
        return destino

    def test_verificar_ods_exige_mimetype_componentes_e_xml_valido(self):
        with zipfile.ZipFile(self.ods) as z:
            antes = A.contagens({n: z.read(n) for n in z.namelist()}, "Object 1/content.xml")
        s = A.ler_serie(self.ods)
        args = (antes, 0, tuple(s[-1]), A.PRIMEIRA_LINHA + len(s) - 1, "Object 1/content.xml")
        self.assertEqual(A.verificar_ods(self.ods, *args), [])
        casos = {"mimetype": self.regravar("a", sem=("mimetype",)),
                 "settings.xml": self.regravar("b", sem=("settings.xml",)),
                 "mal-formado": self.regravar("c", trocar=("styles.xml", b"<a><b></a>"))}
        for esperado, caminho in casos.items():
            with self.subTest(esperado):
                problemas = A.verificar_ods(caminho, *args)
                self.assertTrue(any(esperado in p for p in problemas), problemas)


class TestAuditoria(Base):
    def oficial(self, ajuste=None, sem=()):
        alvo = A.serie_pagina(self.serie)
        serie = {str(c): f"{v:.2f}" for c, v in alvo if c not in sem}
        if ajuste:
            c, delta = ajuste
            serie[str(c)] = f"{float(serie[str(c)]) + delta:.2f}"
        return [{"resultados": [{"series": [{"serie": serie}]}]}]

    def auditar(self, resposta):
        def falso(url, tentativas=2, espera=10):
            self.assertIn("variaveis/2266", url)
            if resposta is None:
                raise A.FalhaDownload("HTTP Error 503")
            return resposta
        A.baixar_json = falso
        return self.em_processo(A.auditar, self.ods)

    def test_igual_ao_oficial(self):
        cod, out = self.auditar(self.oficial())
        self.assertEqual(cod, 0, out)
        self.assertIn("Auditoria ok", out)

    def test_divergencia(self):
        cod, out = self.auditar(self.oficial((200001, 0.05)))
        self.assertEqual(cod, 1, out)
        self.assertIn("janeiro 2000", out)

    def test_base_divergente(self):
        cod, out = self.auditar(self.oficial((A.MES_BASE, 0.10)))
        self.assertEqual(cod, 1, out)

    def test_ibge_fora_e_indisponivel(self):
        cod, out = self.auditar(None)
        self.assertEqual(cod, 2, out)
        self.assertIn("Auditoria nao realizada", out)

    def test_falta_mes_antigo_e_incompleta(self):
        cod, out = self.auditar(self.oficial(sem=(200001,)))
        self.assertEqual(cod, 3, out)
        self.assertIn("Auditoria incompleta", out)

    def test_falta_so_o_ultimo_mes_aprova(self):
        cod, out = self.auditar(self.oficial(sem=(self.serie[-1][0],)))
        self.assertEqual(cod, 0, out)
        self.assertIn("nao foi auditado", out)

    def test_resposta_inesperada_e_incompleta(self):
        cod, out = self.auditar({"erro": "formato novo"})
        self.assertEqual(cod, 3, out)
        self.assertIn("resposta inesperada", out)

    def trocar(self, codigo, valor):
        resp = self.oficial()
        resp[0]["resultados"][0]["series"][0]["serie"][str(codigo)] = valor
        return resp

    def test_nan_infinito_e_texto_estranho_sao_incompletos(self):
        ultimo = self.serie[-1][0]
        for codigo, valor in ((200001, "NaN"), (200001, "Infinity"), (200001, "-inf"),
                              (ultimo, "NaN"), (ultimo, "indisponivel"), (ultimo, None)):
            with self.subTest(codigo=codigo, valor=valor):
                cod, out = self.auditar(self.trocar(codigo, valor))
                self.assertEqual(cod, 3, out)

    def test_indice_nao_positivo_e_incompleto(self):
        cod, out = self.auditar(self.trocar(200001, "0"))
        self.assertEqual(cod, 3, out)
        self.assertIn("nao positivo", out)

    def test_marcadores_oficiais_no_ultimo_mes_aprovam(self):
        for marca in ("...", "-"):
            with self.subTest(marca=marca):
                cod, out = self.auditar(self.trocar(self.serie[-1][0], marca))
                self.assertEqual(cod, 0, out)

    def test_resposta_sem_nenhum_mes_e_incompleta(self):
        cod, out = self.auditar([{"resultados": [{"series": [{"serie": {}}]}]}])
        self.assertEqual(cod, 3, out)

    def test_incompleta_gera_anotacao_de_erro_no_actions(self):
        A.NO_ACTIONS = True
        try:
            cod, out = self.auditar(self.oficial(sem=(200001,)))
        finally:
            A.NO_ACTIONS = False
        self.assertEqual(cod, 3, out)
        self.assertIn("::error title=Atualizar IPCA::Auditoria incompleta", out)

    def test_divergencia_prevalece_sobre_mes_ausente(self):
        cod, out = self.auditar(self.oficial((200001, 0.05), sem=(200002,)))
        self.assertEqual(cod, 1, out)


class TestPagina(Base):
    def test_rodape_nao_presume_fonte_e_rotulo_de_ganho(self):
        self.assertEqual(self.cli("--so-html")[0], 0)
        with open(os.path.join(self.dir, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        self.assertIn('<span id="via">; fonte da última coleta não registrada</span>', html)
        self.assertNotIn('<span id="via">Banco Central', html)
        self.assertIn('"Poder de compra ganho"', html)

    def test_pagina_sempre_com_fim_de_linha_lf(self):
        # modelo com CRLF (como num checkout do Windows) tambem tem que gerar LF
        caminho = os.path.join(self.dir, "modelo.html")
        with open(caminho, "rb") as fh:
            dados = fh.read().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        with open(caminho, "wb") as fh:
            fh.write(dados)
        self.assertEqual(self.cli("--so-html")[0], 0)
        with open(os.path.join(self.dir, "index.html"), "rb") as fh:
            self.assertNotIn(b"\r", fh.read())

    def test_tres_abas_com_cedula_encolhida_no_meio(self):
        self.assertEqual(self.cli("--so-html")[0], 0)
        with open(os.path.join(self.dir, "index.html"), encoding="utf-8") as fh:
            html = fh.read()
        abas = re.findall(r'role="tab" id="(\w+)" aria-controls="(\w+)" data-v="(\w+)"', html)
        self.assertEqual([a[2] for a in abas], ["nota", "encolhida", "grafico"])
        for _, painel, _ in abas:
            self.assertIn(f'id="{painel}" role="tabpanel"', html)


if __name__ == "__main__":
    unittest.main()
