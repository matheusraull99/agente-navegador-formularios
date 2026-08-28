# -*- coding: utf-8 -*-
"""Enviar não é ter dado certo.

Depois do POST o agente lê a tela de confirmação e compara o que ele mandou com
o que o portal diz que gravou. Comparação por essência: dois CNPJs com pontuação
diferente são o mesmo CNPJ; uma razão social truncada NÃO é a mesma razão social.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .campos import normalizar
from .formato import digitos


def essencia(valor: str) -> str:
    """Forma comparável: se é numérico, só os dígitos; senão, texto normalizado."""
    so_num = digitos(valor)
    if so_num and len(so_num) >= max(1, len(normalizar(valor).replace(" ", "")) - 4):
        return so_num
    return normalizar(valor)


@dataclass
class Divergencia:
    """Um campo em que o gravado não bate com o enviado."""

    chave: str
    enviado: str
    gravado: str
    tipo: str


@dataclass
class Veredito:
    """Resultado da conferência pós-envio."""

    ok: bool
    divergencias: list[Divergencia] = field(default_factory=list)
    conferidos: int = 0
    confirmacao_encontrada: bool = True

    @property
    def resumo(self) -> str:
        if not self.confirmacao_encontrada:
            return "sem tela de confirmacao — envio nao comprovado"
        if self.ok:
            return f"{self.conferidos} campos conferidos, todos batem"
        return f"{len(self.divergencias)} divergencia(s) em {self.conferidos} campos conferidos"


def verificar(
    enviados: dict[str, str], gravados: dict[str, str], marcador_ok: bool = True
) -> Veredito:
    """Compara enviado x gravado. HTTP 200 sem confirmação legível já é falha."""
    if not gravados or not marcador_ok:
        return Veredito(ok=False, confirmacao_encontrada=bool(gravados) and marcador_ok)

    divergencias: list[Divergencia] = []
    conferidos = 0
    for chave, enviado in enviados.items():
        if chave not in gravados:
            divergencias.append(Divergencia(chave, enviado, "", "campo ausente na confirmacao"))
            continue
        conferidos += 1
        gravado = gravados[chave]
        if essencia(enviado) == essencia(gravado):
            continue
        if essencia(gravado) and essencia(enviado).startswith(essencia(gravado)):
            tipo = "valor truncado pelo portal"
        elif normalizar(enviado) == normalizar(gravado):
            continue
        else:
            tipo = "valor divergente"
        divergencias.append(Divergencia(chave, enviado, gravado, tipo))

    return Veredito(ok=not divergencias, divergencias=divergencias, conferidos=conferidos)
