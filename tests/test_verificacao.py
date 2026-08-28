# -*- coding: utf-8 -*-
"""Conferência pós-envio: HTTP 200 não é prova de nada."""

import unittest

from agente.campos import extrair_gravados
from agente.verificacao import verificar
from portais.servidor import gravar, html_confirmacao

ENVIADO = {
    "empresa": "Comercial Aurora Distribuidora Ltda",
    "cnpj_masc": "12.345.678/0001-90",
    "valor_doc": "1234,56",
}


class TestVerificacao(unittest.TestCase):
    def test_tudo_igual_passa(self):
        veredito = verificar(ENVIADO, dict(ENVIADO))
        self.assertTrue(veredito.ok)
        self.assertEqual(veredito.conferidos, 3)

    def test_pontuacao_diferente_no_cnpj_nao_e_divergencia(self):
        gravados = dict(ENVIADO, cnpj_masc="12345678000190")
        self.assertTrue(verificar(ENVIADO, gravados).ok)

    def test_valor_truncado_pelo_portal_e_divergencia(self):
        gravados = dict(ENVIADO, empresa="COMERCIAL AURORA DIS")
        veredito = verificar(ENVIADO, gravados)
        self.assertFalse(veredito.ok)
        self.assertEqual(veredito.divergencias[0].chave, "empresa")
        self.assertEqual(veredito.divergencias[0].tipo, "valor truncado pelo portal")

    def test_valor_trocado_e_divergencia(self):
        gravados = dict(ENVIADO, valor_doc="123456,00")
        veredito = verificar(ENVIADO, gravados)
        self.assertFalse(veredito.ok)
        self.assertEqual(veredito.divergencias[0].tipo, "valor divergente")

    def test_campo_que_sumiu_da_confirmacao_e_divergencia(self):
        gravados = {k: v for k, v in ENVIADO.items() if k != "cnpj_masc"}
        veredito = verificar(ENVIADO, gravados)
        self.assertFalse(veredito.ok)
        self.assertEqual(veredito.divergencias[0].tipo, "campo ausente na confirmacao")

    def test_sem_marcador_de_confirmacao_reprova_mesmo_com_valores_certos(self):
        veredito = verificar(ENVIADO, dict(ENVIADO), marcador_ok=False)
        self.assertFalse(veredito.ok)
        self.assertIn("nao comprovado", veredito.resumo)

    def test_portal_delta_realmente_trunca_e_a_conferencia_pega(self):
        gravados = extrair_gravados(html_confirmacao("delta", gravar("delta", ENVIADO)))
        veredito = verificar(ENVIADO, gravados)
        self.assertFalse(veredito.ok)
        self.assertEqual(gravados["empresa"], "COMERCIAL AURORA DIS")

    def test_portal_alfa_grava_o_que_recebe(self):
        gravados = extrair_gravados(html_confirmacao("alfa", gravar("alfa", ENVIADO)))
        self.assertTrue(verificar(ENVIADO, gravados).ok)


if __name__ == "__main__":
    unittest.main()
