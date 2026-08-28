# -*- coding: utf-8 -*-
"""Duas maneiras de dirigir um formulário: Playwright headless ou stdlib.

A interface é a mesma nos dois: abrir, ler o HTML atual, preencher um campo,
enviar. O núcleo do agente (casamento, formato, verificação, memória) não sabe
qual dos dois está embaixo — e por isso roda inteiro nos testes sem navegador.
"""

from __future__ import annotations

import urllib.parse
import urllib.request

from .campos import Campo


class Navegador:
    """Contrato mínimo que o agente usa."""

    def abrir(self, url: str) -> None:
        raise NotImplementedError

    def html(self) -> str:
        raise NotImplementedError

    def preencher(self, campo: Campo, valor: str) -> None:
        raise NotImplementedError

    def enviar(self) -> str:
        raise NotImplementedError

    def fechar(self) -> None:
        pass


class NavegadorPlaywright(Navegador):
    """Chromium headless. Nenhuma janela é aberta."""

    def __init__(self) -> None:
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=True)
        self._page = self._browser.new_page()

    def abrir(self, url: str) -> None:
        self._page.goto(url, wait_until="load")

    def html(self) -> str:
        return self._page.content()

    def preencher(self, campo: Campo, valor: str) -> None:
        alvo = self._page.locator(f'[name="{campo.nome}"]')
        if campo.tipo == "select":
            alvo.select_option(valor)
            self._page.dispatch_event(f'[name="{campo.nome}"]', "change")
        else:
            alvo.fill(valor)

    def enviar(self) -> str:
        self._page.click('button[type="submit"]')
        self._page.wait_for_load_state("load")
        return self._page.content()

    def fechar(self) -> None:
        self._browser.close()
        self._pw.stop()


class NavegadorSimulado(Navegador):
    """Fallback sem browser: urllib + html.parser, com as regras condicionais
    lidas do próprio HTML (``data-revela`` / ``data-bloco``)."""

    def __init__(self) -> None:
        self._url = ""
        self._html = ""
        self._estado: dict[str, str] = {}

    def abrir(self, url: str) -> None:
        self._url = url
        self._estado = {}
        with urllib.request.urlopen(url) as resp:
            self._html = resp.read().decode("utf-8")

    def html(self) -> str:
        return self._html

    def preencher(self, campo: Campo, valor: str) -> None:
        self._estado[campo.nome] = valor
        bloco = campo.revela.get(valor)
        if bloco:
            self._html = self._html.replace(f'data-bloco="{bloco}" hidden', f'data-bloco="{bloco}"')

    def enviar(self) -> str:
        corpo = urllib.parse.urlencode(self._estado).encode("utf-8")
        destino = self._url.rstrip("/") + "/enviar"
        req = urllib.request.Request(
            destino, data=corpo, headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        with urllib.request.urlopen(req) as resp:
            self._html = resp.read().decode("utf-8")
        return self._html


def abrir_navegador(preferir_playwright: bool = True) -> tuple[Navegador, str]:
    """Devolve (navegador, modo). Cai para o simulado se o Playwright faltar."""
    if preferir_playwright:
        try:
            return NavegadorPlaywright(), "playwright-headless"
        except Exception:
            pass
    return NavegadorSimulado(), "simulado-stdlib"
