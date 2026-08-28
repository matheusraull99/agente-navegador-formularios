# -*- coding: utf-8 -*-
"""Casamento semântico campo<->dado, sem navegador nenhum."""

import unittest

from agente.cadastro import CADASTRO
from agente.campos import Campo, extrair_campos
from agente.casamento import Dado, casar, pontuar
from portais.servidor import html_formulario

CNPJ = next(d for d in CADASTRO if d.chave == "cnpj")
RAZAO = next(d for d in CADASTRO if d.chave == "razao_social")
TOMADOR = next(d for d in CADASTRO if d.chave == "cnpj_tomador")


class TestPontuacao(unittest.TestCase):
    def test_rotulo_identico_pontua_maximo(self):
        score, fonte, _ = pontuar(CNPJ, Campo(nome="x", rotulo="CNPJ"))
        self.assertEqual(score, 1.0)
        self.assertEqual(fonte, "rotulo")

    def test_rotulo_mais_longo_pontua_menos_que_o_termo_exato(self):
        curto, _, _ = pontuar(CNPJ, Campo(nome="x", rotulo="CNPJ"))
        longo, _, _ = pontuar(CNPJ, Campo(nome="x", rotulo="CNPJ da matriz consolidada"))
        self.assertLess(longo, curto)

    def test_aria_label_vale_menos_que_rotulo(self):
        por_rotulo, _, _ = pontuar(CNPJ, Campo(nome="x", rotulo="CNPJ"))
        por_aria, fonte, _ = pontuar(CNPJ, Campo(nome="x", aria_label="CNPJ"))
        self.assertEqual(fonte, "aria-label")
        self.assertLess(por_aria, por_rotulo)

    def test_exclusao_impede_confundir_emitente_com_tomador(self):
        campo = Campo(nome="doc_tomador", rotulo="CNPJ do tomador")
        self.assertEqual(pontuar(CNPJ, campo)[0], 0.0)
        self.assertEqual(pontuar(TOMADOR, campo)[0], 1.0)

    def test_acento_e_pontuacao_nao_atrapalham(self):
        score, _, _ = pontuar(RAZAO, Campo(nome="x", rotulo="Razão Social:"))
        self.assertEqual(score, 1.0)

    def test_texto_vizinho_serve_de_evidencia_fraca(self):
        score, fonte, _ = pontuar(CNPJ, Campo(nome="zz9", texto_vizinho="CNPJ"))
        self.assertEqual(fonte, "vizinho")
        self.assertGreater(score, 0.0)


class TestCasamentoNosPortais(unittest.TestCase):
    def _mapa(self, portal):
        campos = extrair_campos(html_formulario(portal))
        resultado = casar(campos, CADASTRO)
        return {e.campo.nome: e.dado.chave for e in resultado.escolhas}, resultado

    def test_alfa_rotulos_diretos(self):
        mapa, _ = self._mapa("alfa")
        self.assertEqual(mapa["cnpj"], "cnpj")
        self.assertEqual(mapa["razao_social"], "razao_social")
        self.assertEqual(mapa["uf"], "uf")

    def test_beta_com_rotulos_diferentes_chega_no_mesmo_lugar(self):
        mapa, _ = self._mapa("beta")
        self.assertEqual(mapa["doc_emit"], "cnpj")
        self.assertEqual(mapa["nm_empresarial"], "razao_social")
        self.assertEqual(mapa["vl_total"], "valor")

    def test_gama_usa_aria_label_quando_nao_ha_label(self):
        mapa, resultado = self._mapa("gama")
        self.assertEqual(mapa["doc"], "cnpj")
        self.assertEqual(mapa["rz_emit"], "razao_social")
        self.assertTrue(all(e.fonte == "aria-label" for e in resultado.escolhas))

    def test_campo_oculto_nao_entra_no_casamento(self):
        mapa, _ = self._mapa("gama")
        self.assertNotIn("doc_tomador", mapa)

    def test_um_dado_nao_vai_para_dois_campos(self):
        _, resultado = self._mapa("delta")
        chaves = [e.dado.chave for e in resultado.escolhas]
        self.assertEqual(len(chaves), len(set(chaves)))


class TestLimiar(unittest.TestCase):
    def test_campo_desconhecido_vira_pendencia_em_vez_de_chute(self):
        campos = extrair_campos(html_formulario("delta"))
        resultado = casar(campos, CADASTRO)
        pendentes = {c.nome: s for c, s in resultado.pendencias}
        self.assertIn("cod_doc_convenio", pendentes)
        self.assertLess(pendentes["cod_doc_convenio"], 0.55)

    def test_limiar_alto_derruba_ate_evidencia_media(self):
        campos = [Campo(nome="g", aria_label="Tipo de operacao")]
        dados = [Dado("tipo_operacao", "servico", ("tipo operacao",))]
        self.assertEqual(len(casar(campos, dados, limiar=0.55).escolhas), 1)
        severo = casar(campos, dados, limiar=0.95)
        self.assertEqual(severo.escolhas, [])
        self.assertEqual(len(severo.pendencias), 1)

    def test_dado_sem_campo_correspondente_e_reportado(self):
        campos = extrair_campos(html_formulario("delta"))
        resultado = casar(campos, CADASTRO)
        self.assertIn("uf", [d.chave for d in resultado.dados_sem_campo])


if __name__ == "__main__":
    unittest.main()
