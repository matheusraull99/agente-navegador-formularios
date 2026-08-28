# -*- coding: utf-8 -*-
"""Formato do campo: maxlength, só dígitos, máscara e opções de select."""

import unittest

from agente.campos import Campo
from agente.formato import aplicar_mascara, escolher_opcao, formatar

CNPJ = "12.345.678/0001-90"


class TestMaxlength(unittest.TestCase):
    def test_cnpj_pontuado_em_campo_de_14_perde_a_pontuacao(self):
        pronto = formatar(CNPJ, Campo(nome="doc", maxlength=14))
        self.assertTrue(pronto.ok)
        self.assertEqual(pronto.valor, "12345678000190")
        self.assertIn("pontuacao removida", pronto.ajuste)

    def test_campo_grande_recebe_o_valor_como_esta(self):
        pronto = formatar(CNPJ, Campo(nome="doc", maxlength=18))
        self.assertEqual(pronto.valor, CNPJ)
        self.assertEqual(pronto.ajuste, "")

    def test_texto_longo_demais_e_recusado_em_vez_de_truncado_calado(self):
        pronto = formatar("Comercial Aurora Distribuidora Ltda", Campo(nome="rz", maxlength=20))
        self.assertFalse(pronto.ok)
        self.assertIn("maxlength", pronto.motivo)


class TestSomenteDigitos(unittest.TestCase):
    def test_campo_declarado_como_digitos(self):
        pronto = formatar(CNPJ, Campo(nome="doc", somente_digitos=True))
        self.assertEqual(pronto.valor, "12345678000190")
        self.assertEqual(pronto.ajuste, "somente digitos")

    def test_type_number_tambem_conta(self):
        self.assertEqual(formatar(CNPJ, Campo(nome="d", tipo="number")).valor, "12345678000190")

    def test_digitos_que_estouram_o_maxlength_sao_recusados(self):
        pronto = formatar(CNPJ, Campo(nome="d", somente_digitos=True, maxlength=11))
        self.assertFalse(pronto.ok)


class TestMascara(unittest.TestCase):
    def test_mascara_aplicada_sobre_digitos(self):
        self.assertEqual(
            aplicar_mascara("12345678000190", "##.###.###/####-##"), "12.345.678/0001-90"
        )

    def test_valor_ja_pontuado_nao_duplica_pontuacao(self):
        pronto = formatar(CNPJ, Campo(nome="c", mascara="##.###.###/####-##", maxlength=18))
        self.assertEqual(pronto.valor, CNPJ)

    def test_mascara_maior_que_o_maxlength_e_recusada(self):
        pronto = formatar(CNPJ, Campo(nome="c", mascara="##.###.###/####-##", maxlength=14))
        self.assertFalse(pronto.ok)


class TestSelect(unittest.TestCase):
    OPCOES = [("", "--"), ("SP", "SP"), ("RJ", "RJ")]

    def test_opcao_encontrada_por_value(self):
        self.assertEqual(escolher_opcao("SP", self.OPCOES), "SP")

    def test_opcao_encontrada_por_rotulo_com_acento(self):
        opcoes = [("servico", "Prestacao de servico"), ("mercadoria", "Circulacao de mercadoria")]
        self.assertEqual(escolher_opcao("Prestação de serviço", opcoes), "servico")

    def test_valor_sem_opcao_e_recusado_em_vez_de_digitado(self):
        pronto = formatar("ZZ", Campo(nome="uf", tipo="select", opcoes=self.OPCOES))
        self.assertFalse(pronto.ok)
        self.assertIn("nenhuma opcao", pronto.motivo)


if __name__ == "__main__":
    unittest.main()
