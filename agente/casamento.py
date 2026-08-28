# -*- coding: utf-8 -*-
"""Casamento semântico entre o dado que eu tenho e o campo que a página mostra.

A ideia: cada campo carrega várias evidências (rótulo, ``name``, ``placeholder``,
``aria-label``, texto vizinho) e cada dado carrega termos que costumam nomeá-lo.
O casamento é o melhor par (dado, campo) por pontuação — e, abaixo do limiar,
o agente NÃO chuta: devolve o campo como pendência para um humano decidir.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .campos import Campo, tokens

LIMIAR_PADRAO = 0.55


@dataclass(frozen=True)
class Dado:
    """Um dado do cadastro e os termos pelos quais os portais costumam chamá-lo."""

    chave: str
    valor: str
    termos: tuple[str, ...]
    exclui: tuple[str, ...] = ()


def _similaridade(termo: str, evidencia: str) -> float:
    """Sobreposição de tokens normalizada pelo maior lado (0.0 a 1.0)."""
    a, b = tokens(termo), tokens(evidencia)
    if not a or not b:
        return 0.0
    return len(a & b) / max(len(a), len(b))


def pontuar(dado: Dado, campo: Campo) -> tuple[float, str, str]:
    """Pontua um par (dado, campo). Devolve (score, fonte vencedora, evidência)."""
    melhor = (0.0, "", "")
    for fonte, texto, peso in campo.evidencias():
        vistos = tokens(texto)
        if any(tokens(x) & vistos for x in dado.exclui):
            continue  # a própria página diz que este campo é de OUTRA entidade
        for termo in dado.termos:
            score = peso * _similaridade(termo, texto)
            if score > melhor[0]:
                melhor = (round(score, 3), fonte, texto)
    return melhor


@dataclass
class Escolha:
    """Uma decisão do agente: este dado vai neste campo, com esta justificativa."""

    campo: Campo
    dado: Dado
    score: float
    fonte: str
    evidencia: str
    origem: str = "semantico"


@dataclass
class Resultado:
    """O que o agente decidiu e o que ele não teve coragem de decidir."""

    escolhas: list[Escolha] = field(default_factory=list)
    pendencias: list[tuple[Campo, float]] = field(default_factory=list)
    dados_sem_campo: list[Dado] = field(default_factory=list)
    pares_avaliados: int = 0

    def por_campo(self) -> dict[str, Escolha]:
        return {e.campo.nome: e for e in self.escolhas}


def casar(
    campos: list[Campo],
    dados: list[Dado],
    limiar: float = LIMIAR_PADRAO,
    mapa_aprendido: dict[str, str] | None = None,
) -> Resultado:
    """Casa dados e campos visíveis.

    Se ``mapa_aprendido`` cobrir o campo, usa direto (execução determinística).
    Senão pontua todos os pares e resolve em ordem decrescente de score, um dado
    por campo. Campo visível que ficar abaixo do limiar vira pendência.
    """
    mapa_aprendido = mapa_aprendido or {}
    por_chave = {d.chave: d for d in dados}
    visiveis = [c for c in campos if c.visivel]
    resultado = Resultado()
    usados: set[str] = set()
    resolvidos: set[str] = set()

    for campo in visiveis:
        chave = mapa_aprendido.get(campo.nome)
        if chave and chave in por_chave and chave not in usados:
            resultado.escolhas.append(
                Escolha(campo, por_chave[chave], 1.0, "mapa", "mapa aprendido", "aprendido")
            )
            usados.add(chave)
            resolvidos.add(campo.nome)

    pares = []
    for campo in visiveis:
        if campo.nome in resolvidos:
            continue
        for dado in dados:
            score, fonte, evidencia = pontuar(dado, campo)
            if score > 0:
                pares.append((score, fonte, evidencia, campo, dado))
    pares.sort(key=lambda p: (-p[0], p[3].nome, p[4].chave))

    melhor_por_campo: dict[str, float] = {}
    for score, fonte, evidencia, campo, dado in pares:
        melhor_por_campo[campo.nome] = max(melhor_por_campo.get(campo.nome, 0.0), score)
        if campo.nome in resolvidos or dado.chave in usados or score < limiar:
            continue
        resultado.escolhas.append(Escolha(campo, dado, score, fonte, evidencia))
        resolvidos.add(campo.nome)
        usados.add(dado.chave)

    for campo in visiveis:
        if campo.nome not in resolvidos:
            resultado.pendencias.append((campo, round(melhor_por_campo.get(campo.nome, 0.0), 3)))
    resultado.dados_sem_campo = [d for d in dados if d.chave not in usados]
    resultado.pares_avaliados = len(pares)
    return resultado
