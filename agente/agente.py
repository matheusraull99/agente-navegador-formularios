# -*- coding: utf-8 -*-
"""O agente: lê a página, decide, preenche, reavalia, envia e CONFERE.

Não existe roteiro por portal. O ciclo é sempre o mesmo:

1. lê os campos visíveis e casa cada dado com um campo por evidência;
2. adapta cada valor ao formato que o campo declara;
3. preenche e RELÊ a página — se apareceu campo novo (condicional), repete;
4. envia e confere a tela de confirmação contra o que foi enviado;
5. só se a conferência passar, salva o mapa aprendido daquele portal.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .campos import Campo, extrair_campos, extrair_gravados
from .casamento import LIMIAR_PADRAO, Dado, Resultado, casar
from .formato import formatar
from .memoria import Memoria
from .navegador import Navegador
from .verificacao import Veredito, verificar

MAX_RODADAS = 5


@dataclass
class Preenchimento:
    """Um campo efetivamente preenchido."""

    campo: str
    chave: str
    valor_digitado: str
    score: float
    fonte: str
    evidencia: str
    ajuste: str
    origem: str
    rodada: int


@dataclass
class Relatorio:
    """Tudo o que aconteceu em um portal."""

    portal: str
    modo_decisao: str = "semantico"
    rodadas: int = 0
    preenchidos: list[Preenchimento] = field(default_factory=list)
    pendencias: list[tuple[str, str, float]] = field(default_factory=list)
    recusas_de_formato: list[tuple[str, str]] = field(default_factory=list)
    campos_condicionais: list[str] = field(default_factory=list)
    veredito: Veredito | None = None
    aprendeu: bool = False
    pares_avaliados: int = 0
    ms: float = 0.0

    @property
    def ok(self) -> bool:
        return bool(self.veredito and self.veredito.ok and not self.recusas_de_formato)


def _mapa_confirmado(relatorio: Relatorio) -> dict[str, str]:
    return {p.campo: p.chave for p in relatorio.preenchidos}


def executar(
    navegador: Navegador,
    url: str,
    portal: str,
    dados: list[Dado],
    memoria: Memoria | None = None,
    limiar: float = LIMIAR_PADRAO,
    log=lambda *_: None,
) -> Relatorio:
    """Preenche o formulário de ``url`` com ``dados`` e devolve o relatório."""
    relatorio = Relatorio(portal=portal)
    inicio = time.perf_counter()
    navegador.abrir(url)

    campos_iniciais = extrair_campos(navegador.html())
    mapa = memoria.obter(portal, campos_iniciais) if memoria else None
    if mapa:
        relatorio.modo_decisao = "mapa aprendido"
        log("OK", f"mapa aprendido de {portal} aplicado: {len(mapa)} campos, sem pontuar nada")
    elif memoria:
        log("WARN", f"{portal}: {memoria.motivo_invalidacao(portal, campos_iniciais)} — vou pensar")

    ja_preenchidos: set[str] = set()
    conhecidos = {c.nome for c in campos_iniciais}
    enviados: dict[str, str] = {}

    for rodada in range(1, MAX_RODADAS + 1):
        campos = extrair_campos(navegador.html())
        visiveis = [c for c in campos if c.visivel]
        conhecidos |= {c.nome for c in campos}

        pendentes = [c for c in visiveis if c.nome not in ja_preenchidos]
        if not pendentes:
            relatorio.rodadas = rodada - 1
            break
        relatorio.rodadas = rodada

        resultado: Resultado = casar(pendentes, dados, limiar, mapa)
        relatorio.pares_avaliados += resultado.pares_avaliados
        _registrar_pendencias(relatorio, resultado, limiar)

        preencheu_algo = False
        for escolha in resultado.escolhas:
            pronto = formatar(escolha.dado.valor, escolha.campo)
            if not pronto.ok:
                relatorio.recusas_de_formato.append((escolha.campo.nome, pronto.motivo))
                log("ERRO", f"{escolha.campo.nome}: {pronto.motivo}")
                continue
            navegador.preencher(escolha.campo, pronto.valor)
            enviados[escolha.campo.nome] = pronto.valor
            ja_preenchidos.add(escolha.campo.nome)
            preencheu_algo = True
            relatorio.preenchidos.append(
                Preenchimento(
                    campo=escolha.campo.nome,
                    chave=escolha.dado.chave,
                    valor_digitado=pronto.valor,
                    score=escolha.score,
                    fonte=escolha.fonte,
                    evidencia=escolha.evidencia,
                    ajuste=pronto.ajuste,
                    origem=escolha.origem,
                    rodada=rodada,
                )
            )
        if not preencheu_algo:
            break

        depois = [c for c in extrair_campos(navegador.html()) if c.visivel]
        surgidos = [c.nome for c in depois if c.nome not in {x.nome for x in visiveis}]
        if surgidos:
            relatorio.campos_condicionais.extend(surgidos)
            log("WARN", f"campo condicional apareceu apos preencher: {', '.join(surgidos)}")
            continue
        break

    html_final = navegador.enviar()
    gravados = extrair_gravados(html_final)
    marcador = 'data-confirmacao="1"' in html_final
    relatorio.veredito = verificar(enviados, gravados, marcador_ok=marcador)

    relatorio.ms = (time.perf_counter() - inicio) * 1000
    if memoria and relatorio.ok:
        memoria.guardar(portal, campos_iniciais, _mapa_confirmado(relatorio))
        relatorio.aprendeu = True
    return relatorio


def _registrar_pendencias(relatorio: Relatorio, resultado: Resultado, limiar: float) -> None:
    """Campo visível abaixo do limiar vira pedido de ajuda, uma vez só."""
    ja = {p[0] for p in relatorio.pendencias}
    for campo, melhor in resultado.pendencias:
        if campo.nome not in ja:
            relatorio.pendencias.append((campo.nome, _descrever(campo), melhor))


def _descrever(campo: Campo) -> str:
    for _, texto, _ in campo.evidencias():
        if texto:
            return texto
    return campo.nome
