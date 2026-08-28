# -*- coding: utf-8 -*-
"""Leitura de um formulário HTML como uma lista de campos com suas evidências.

O agente não recebe seletor nenhum: ele lê a página e monta, para cada campo,
tudo o que a página diz sobre aquele campo (rótulo, ``name``, ``placeholder``,
``aria-label``, texto vizinho) mais as restrições de formato que o campo
declara (``maxlength``, ``type``, máscara, opções de ``select``).

Só biblioteca padrão: ``html.parser``. É esse módulo que permite testar o
núcleo do agente sem abrir navegador nenhum.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser

PALAVRAS_VAZIAS = {"do", "da", "de", "dos", "das", "e", "o", "a", "os", "as", "em", "no", "na"}


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento, sem pontuação — pontuação vira espaço."""
    if not texto:
        return ""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    limpo = "".join(c if c.isalnum() else " " for c in sem_acento.lower())
    return " ".join(limpo.split())


def tokens(texto: str) -> set[str]:
    """Conjunto de tokens úteis (sem preposições) de um texto qualquer."""
    return {t for t in normalizar(texto).split() if t not in PALAVRAS_VAZIAS}


@dataclass
class Campo:
    """Um campo preenchível e todas as evidências que a página dá sobre ele."""

    nome: str
    tipo: str = "text"
    rotulo: str = ""
    placeholder: str = ""
    aria_label: str = ""
    texto_vizinho: str = ""
    maxlength: int | None = None
    mascara: str = ""
    somente_digitos: bool = False
    opcoes: list[tuple[str, str]] = field(default_factory=list)
    visivel: bool = True
    revela: dict[str, str] = field(default_factory=dict)

    def evidencias(self) -> list[tuple[str, str, float]]:
        """(fonte, texto, peso) — o peso reflete o quanto a fonte costuma acertar."""
        brutas = [
            ("rotulo", self.rotulo, 1.00),
            ("aria-label", self.aria_label, 0.90),
            ("name", self.nome, 0.80),
            ("placeholder", self.placeholder, 0.60),
            ("vizinho", self.texto_vizinho, 0.40),
        ]
        return [(f, t, p) for f, t, p in brutas if t]


class _LeitorFormulario(HTMLParser):
    """Percorre o HTML acumulando campos, rótulos e o texto ao redor."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.campos: list[Campo] = []
        self._rotulos: dict[str, str] = {}
        self._rotulo_atual: str | None = None
        self._texto_atual: list[str] = []
        self._campo_aberto: Campo | None = None
        self._opcao: tuple[str, list[str]] | None = None
        self._oculto = 0
        self._ultimo_texto = ""

    # -- utilidades -------------------------------------------------------
    @staticmethod
    def _attrs(pares) -> dict[str, str]:
        return {k.lower(): (v or "") for k, v in pares}

    def _fechar_texto(self) -> None:
        junto = " ".join(" ".join(self._texto_atual).split())
        if junto:
            self._ultimo_texto = junto
        self._texto_atual = []

    # -- tags -------------------------------------------------------------
    def handle_starttag(self, tag, attrs):
        a = self._attrs(attrs)
        if "hidden" in a:
            self._oculto += 1
            a["__abriu_oculto"] = "1"
        if tag == "label":
            self._fechar_texto()
            self._rotulo_atual = a.get("for", "")
            self._texto_atual = []
        elif tag in ("input", "textarea", "select"):
            if a.get("type", "text") in ("submit", "button", "hidden"):
                return
            self._fechar_texto()
            campo = Campo(
                nome=a.get("name", "") or a.get("id", ""),
                tipo="select" if tag == "select" else a.get("type", "text"),
                placeholder=a.get("placeholder", ""),
                aria_label=a.get("aria-label", ""),
                texto_vizinho=self._ultimo_texto,
                maxlength=int(a["maxlength"]) if a.get("maxlength", "").isdigit() else None,
                mascara=a.get("data-mascara", ""),
                somente_digitos=a.get("data-formato", "") == "digitos"
                or a.get("inputmode", "") == "numeric",
                visivel=self._oculto == 0,
            )
            campo.identificador = a.get("id", "")  # type: ignore[attr-defined]
            if tag == "select":
                self._campo_aberto = campo
            self.campos.append(campo)
        elif tag == "option" and self._campo_aberto is not None:
            self._opcao = (a.get("value", ""), [])
            if a.get("data-revela"):
                self._campo_aberto.revela[a.get("value", "")] = a["data-revela"]

    def handle_endtag(self, tag):
        if tag == "label":
            texto = " ".join(" ".join(self._texto_atual).split())
            if self._rotulo_atual:
                self._rotulos[self._rotulo_atual] = texto
            self._ultimo_texto = texto
            self._texto_atual = []
            self._rotulo_atual = None
        elif tag == "option" and self._opcao is not None and self._campo_aberto is not None:
            valor, partes = self._opcao
            rotulo = " ".join(" ".join(partes).split())
            self._campo_aberto.opcoes.append((valor or rotulo, rotulo or valor))
            self._opcao = None
        elif tag == "select":
            self._campo_aberto = None
        elif tag in ("div", "fieldset", "p", "section", "span"):
            self._fechar_texto()

    def handle_data(self, data):
        if self._opcao is not None:
            self._opcao[1].append(data)
        else:
            self._texto_atual.append(data)


def extrair_campos(html: str) -> list[Campo]:
    """Lista os campos preenchíveis do HTML, com rótulo resolvido por ``for``."""
    leitor = _LeitorFormulario()
    leitor.feed(html)
    leitor.close()
    for campo in leitor.campos:
        ident = getattr(campo, "identificador", "")
        if ident and ident in leitor._rotulos:
            campo.rotulo = leitor._rotulos[ident]
        elif campo.nome in leitor._rotulos:
            campo.rotulo = leitor._rotulos[campo.nome]
        elif not campo.rotulo:
            campo.rotulo = ""
    return leitor.campos


def extrair_gravados(html: str) -> dict[str, str]:
    """Lê a tela de confirmação: cada ``data-gravado="campo"`` é um valor gravado."""

    class _Confirmacao(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.valores: dict[str, str] = {}
            self._chave: str | None = None
            self._buf: list[str] = []

        def handle_starttag(self, tag, attrs):
            a = {k.lower(): (v or "") for k, v in attrs}
            if "data-gravado" in a:
                self._chave = a["data-gravado"]
                self._buf = []

        def handle_endtag(self, tag):
            if self._chave is not None:
                self.valores[self._chave] = " ".join(" ".join(self._buf).split())
                self._chave = None

        def handle_data(self, data):
            if self._chave is not None:
                self._buf.append(data)

    leitor = _Confirmacao()
    leitor.feed(html)
    leitor.close()
    return leitor.valores
