# -*- coding: utf-8 -*-
"""Fluxo completo do agente sem navegador e sem rede: campo condicional,
memória por portal e a falha do portal que trunca."""

import tempfile
import unittest
from pathlib import Path

from agente.agente import executar
from agente.cadastro import CADASTRO
from agente.campos import extrair_campos
from agente.memoria import Memoria, impressao
from agente.navegador import Navegador
from portais.servidor import FORMULARIOS, gravar, html_confirmacao, html_formulario


class NavegadorDeTeste(Navegador):
    """Formulário na memória: mesmas regras do mock, zero HTTP e zero browser."""

    def __init__(self):
        self.portal = ""
        self._html = ""
        self.estado = {}
        self.envios = 0

    def abrir(self, url):
        self.portal = url.rsplit("/", 1)[-1]
        self._html = html_formulario(self.portal)
        self.estado = {}

    def html(self):
        return self._html

    def preencher(self, campo, valor):
        self.estado[campo.nome] = valor
        bloco = campo.revela.get(valor)
        if bloco:
            self._html = self._html.replace(f'data-bloco="{bloco}" hidden', f'data-bloco="{bloco}"')

    def enviar(self):
        self.envios += 1
        self._html = html_confirmacao(self.portal, gravar(self.portal, self.estado))
        return self._html


class TestFluxo(unittest.TestCase):
    def setUp(self):
        self.nav = NavegadorDeTeste()

    def _rodar(self, portal, memoria=None):
        return executar(self.nav, f"http://teste/{portal}", portal, CADASTRO, memoria)

    def test_os_tres_portais_bem_comportados_passam(self):
        for portal in ("alfa", "beta", "gama"):
            with self.subTest(portal=portal):
                self.assertTrue(self._rodar(portal).ok)

    def test_campo_condicional_e_preenchido_em_uma_segunda_rodada(self):
        rel = self._rodar("gama")
        self.assertEqual(rel.campos_condicionais, ["doc_tomador"])
        self.assertEqual(rel.rodadas, 2)
        tomador = [p for p in rel.preenchidos if p.campo == "doc_tomador"][0]
        self.assertEqual(tomador.rodada, 2)
        self.assertEqual(tomador.chave, "cnpj_tomador")

    def test_sem_reavaliar_a_pagina_o_condicional_ficaria_vazio(self):
        campos = [c for c in extrair_campos(html_formulario("gama")) if c.visivel]
        self.assertNotIn("doc_tomador", [c.nome for c in campos])

    def test_delta_envia_com_http_200_e_ainda_assim_falha(self):
        rel = self._rodar("delta")
        self.assertEqual(self.nav.envios, 1)
        self.assertFalse(rel.ok)
        self.assertEqual(rel.veredito.divergencias[0].chave, "empresa")
        self.assertFalse(rel.aprendeu)

    def test_delta_devolve_o_campo_desconhecido_para_humano(self):
        rel = self._rodar("delta")
        self.assertEqual([p[0] for p in rel.pendencias], ["cod_doc_convenio"])


class TestMemoria(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.memoria = Memoria(Path(self.tmp.name) / "mapas.json")
        self.addCleanup(self.tmp.cleanup)

    def _rodar(self, portal):
        nav = NavegadorDeTeste()
        return executar(nav, f"http://teste/{portal}", portal, CADASTRO, self.memoria)

    def test_primeira_execucao_pontua_e_a_segunda_nao(self):
        primeira = self._rodar("beta")
        self.assertTrue(primeira.aprendeu)
        self.assertGreater(primeira.pares_avaliados, 0)
        segunda = self._rodar("beta")
        self.assertEqual(segunda.modo_decisao, "mapa aprendido")
        self.assertEqual(segunda.pares_avaliados, 0)
        self.assertTrue(segunda.ok)

    def test_mapa_aprendido_leva_aos_mesmos_campos(self):
        esperado = {p.campo: p.chave for p in self._rodar("alfa").preenchidos}
        self.assertEqual({p.campo: p.chave for p in self._rodar("alfa").preenchidos}, esperado)

    def test_mapa_e_persistido_em_disco(self):
        self._rodar("alfa")
        outra = Memoria(self.memoria.caminho)
        campos = extrair_campos(html_formulario("alfa"))
        self.assertEqual(outra.obter("alfa", campos)["cnpj"], "cnpj")

    def test_portal_que_mudou_o_formulario_invalida_o_mapa(self):
        self._rodar("alfa")
        campos = extrair_campos(html_formulario("beta"))
        self.assertIsNone(self.memoria.obter("alfa", campos))
        self.assertIn("formulario mudou", self.memoria.motivo_invalidacao("alfa", campos))

    def test_portal_nunca_visto_nao_tem_mapa(self):
        campos = extrair_campos(html_formulario("gama"))
        self.assertIsNone(self.memoria.obter("gama", campos))
        self.assertEqual(self.memoria.motivo_invalidacao("gama", campos), "portal nunca visto")

    def test_envio_reprovado_nao_vira_aprendizado(self):
        self._rodar("delta")
        self.assertNotIn("delta", self.memoria.dados)

    def test_impressao_muda_quando_o_formulario_muda(self):
        base = impressao(extrair_campos(html_formulario("alfa")))
        mexido = html_formulario("alfa").replace('name="uf"', 'name="uf_sigla"')
        self.assertNotEqual(base, impressao(extrair_campos(mexido)))

    def test_todos_os_portais_do_mock_sao_exercitados(self):
        self.assertEqual(sorted(FORMULARIOS), ["alfa", "beta", "delta", "gama"])


if __name__ == "__main__":
    unittest.main()
