# -*- coding: utf-8 -*-
"""Respeitar o formato que o campo declara antes de digitar qualquer coisa.

O erro clássico é jogar ``12.345.678/0001-90`` num campo com ``maxlength=14``:
o navegador aceita, corta em 14 caracteres e grava ``12.345.678/000`` — HTTP 200,
dado errado. Aqui o valor é adaptado ao campo ANTES da digitação: só dígitos,
máscara, limite de tamanho e opção de ``select``.
"""

from __future__ import annotations

from dataclasses import dataclass

from .campos import Campo, normalizar


@dataclass
class ValorFormatado:
    """O valor pronto para digitar e o porquê da adaptação."""

    valor: str
    ajuste: str = ""
    ok: bool = True
    motivo: str = ""


def digitos(valor: str) -> str:
    return "".join(c for c in valor if c.isdigit())


def aplicar_mascara(valor: str, mascara: str) -> str:
    """Preenche a máscara consumindo os dígitos do valor. ``#`` é um dígito."""
    fonte = list(digitos(valor))
    saida = []
    for c in mascara:
        if c == "#":
            if not fonte:
                break
            saida.append(fonte.pop(0))
        else:
            saida.append(c)
    return "".join(saida)


def escolher_opcao(valor: str, opcoes: list[tuple[str, str]]) -> str | None:
    """Casa o valor com uma opção do select por value ou por rótulo normalizado."""
    alvo = normalizar(valor)
    for value, rotulo in opcoes:
        if normalizar(value) == alvo or normalizar(rotulo) == alvo:
            return value
    for value, rotulo in opcoes:
        if alvo and (alvo in normalizar(rotulo) or normalizar(rotulo).startswith(alvo)):
            return value
    return None


def formatar(valor: str, campo: Campo) -> ValorFormatado:
    """Adapta ``valor`` às restrições declaradas por ``campo``."""
    if campo.tipo == "select":
        escolhida = escolher_opcao(valor, campo.opcoes)
        if escolhida is None:
            return ValorFormatado(
                valor, ok=False, motivo=f"nenhuma opcao de select corresponde a {valor!r}"
            )
        return ValorFormatado(escolhida, ajuste="opcao de select")

    if campo.mascara:
        mascarado = aplicar_mascara(valor, campo.mascara)
        if campo.maxlength and len(mascarado) > campo.maxlength:
            return ValorFormatado(
                mascarado, ok=False, motivo="mascara maior que o maxlength do campo"
            )
        return ValorFormatado(mascarado, ajuste=f"mascara {campo.mascara}")

    if campo.somente_digitos or campo.tipo in ("number", "tel"):
        so_num = digitos(valor)
        ajuste = "somente digitos" if so_num != valor else ""
        if campo.maxlength and len(so_num) > campo.maxlength:
            return ValorFormatado(so_num, ok=False, motivo="valor maior que o maxlength do campo")
        return ValorFormatado(so_num, ajuste=ajuste)

    if campo.maxlength and len(valor) > campo.maxlength:
        so_num = digitos(valor)
        if so_num and len(so_num) <= campo.maxlength and len(so_num) >= campo.maxlength - 2:
            return ValorFormatado(
                so_num, ajuste=f"pontuacao removida ({len(valor)} > maxlength {campo.maxlength})"
            )
        return ValorFormatado(
            valor[: campo.maxlength],
            ok=False,
            motivo=f"valor com {len(valor)} chars nao cabe em maxlength {campo.maxlength}",
        )

    return ValorFormatado(valor)
