# -*- coding: utf-8 -*-
"""Demo: o MESMO cadastro lançado em quatro portais com formulários diferentes.

O que o demo prova, na ordem:

1. o agente casa dado e campo por evidência (rótulo, name, placeholder,
   aria-label) e mostra o score de cada decisão;
2. abaixo do limiar ele NÃO chuta — devolve o campo para um humano;
3. ele respeita o formato do campo (maxlength, só dígitos, máscara, select);
4. um campo condicional aparece depois do preenchimento e ele reavalia a página;
5. depois de enviar, ele CONFERE a tela de confirmação — e reprova o portal que
   devolveu HTTP 200 tendo truncado a razão social;
6. na segunda passada, os portais aprovados usam o mapa aprendido: zero
   pontuação, execução determinística.

Uso:
  python demo.py               # Playwright headless (padrão, nenhuma janela)
  python demo.py --simulado    # sem navegador: urllib + html.parser
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from agente.agente import Relatorio, executar
from agente.cadastro import CADASTRO
from agente.casamento import LIMIAR_PADRAO
from agente.memoria import Memoria
from agente.navegador import abrir_navegador
from portais.servidor import iniciar

PORTAIS = [
    ("alfa", "rotulos diretos, CNPJ aceita pontuacao"),
    ("beta", "ordem trocada, CNPJ maxlength=14, UF em select"),
    ("gama", "sem label (so aria-label) + campo condicional"),
    ("delta", "mascara no CNPJ, campo desconhecido, servidor que trunca"),
]

SAIDA = Path(__file__).parent / "saidas"


def linha(prefixo: str, texto: str) -> None:
    print(f"[{prefixo}] {texto}"[:104])


def cru(texto: str) -> None:
    print(texto[:104])


def titulo(texto: str) -> None:
    print()
    cru(f"--- {texto} ---")


def relatar(rel: Relatorio, detalhado: bool) -> None:
    """Imprime o que o agente decidiu naquele portal."""
    for numero in range(1, max([p.rodada for p in rel.preenchidos] or [1]) + 1):
        for p in [x for x in rel.preenchidos if x.rodada == numero]:
            if detalhado:
                evid = p.evidencia if len(p.evidencia) <= 30 else p.evidencia[:29] + "~"
                cru(f"       {p.campo:17} <- {p.chave:14} {p.score:.2f}  {p.fonte}: {evid!r}")
                if p.ajuste:
                    cru(f"       {'':17}    formato: {p.ajuste} -> {p.valor_digitado!r}")
        if numero == 1:
            for nome in rel.campos_condicionais:
                linha("WARN", f"campo condicional apareceu: {nome} — reavaliei a pagina inteira")
    for nome, descricao, score in rel.pendencias:
        linha("WARN", f'{nome} "{descricao}": melhor evidencia {score:.2f} < limiar {LIMIAR_PADRAO}')
        cru("       o agente nao chuta: campo deixado para decisao humana")


def conferir(rel: Relatorio) -> None:
    """Imprime a conferência pós-envio — a parte que quase ninguém faz."""
    ver = rel.veredito
    assert ver is not None
    if ver.ok:
        linha("OK", f"conferencia pos-envio: {ver.resumo}")
        if rel.aprendeu:
            cru(f"       mapa de {rel.portal} aprendido e salvo ({len(rel.preenchidos)} campos)")
        return
    linha("ERRO", "portal respondeu HTTP 200 e tela de confirmacao — e mesmo assim reprovou")
    for d in ver.divergencias:
        cru(f"       {d.chave}: enviei {d.enviado!r}")
        cru(f"       {'':{len(d.chave)}}  gravou {d.gravado!r}  ({d.tipo})")
    linha("ERRO", f"{rel.portal} marcado como FALHA — mapa NAO aprendido (envio errado nao ensina)")


def rodada(nome: str, base: str, memoria: Memoria, detalhado: bool) -> list[Relatorio]:
    navegador, modo = abrir_navegador("--simulado" not in sys.argv)
    linha("OK", f"navegador: {modo} (nenhuma janela grafica aberta)")
    relatorios = []
    try:
        for portal, pista in PORTAIS:
            titulo(f"{nome} | portal {portal} — {pista}")
            rel = executar(
                navegador, f"{base}/{portal}", portal, CADASTRO, memoria, log=lambda *_: None
            )
            if rel.modo_decisao == "mapa aprendido":
                linha("OK", f"mapa aprendido aplicado: {len(rel.preenchidos)} campos, 0 pares")
            else:
                linha(
                    "OK",
                    f"{len(rel.preenchidos)} campos casados em {rel.rodadas} rodada(s), "
                    f"{rel.pares_avaliados} pares pontuados",
                )
            relatar(rel, detalhado)
            conferir(rel)
            relatorios.append(rel)
    finally:
        navegador.fechar()
    return relatorios


def main() -> int:
    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    memoria = Memoria(SAIDA / "mapas.json")

    servidor, base = iniciar()
    cru("agente-navegador-formularios — o mesmo cadastro em 4 portais diferentes")
    linha("OK", f"portais-mock no ar em {base}: alfa, beta, gama, delta")
    cnpj = next(d for d in CADASTRO if d.chave == "cnpj").valor
    razao = next(d for d in CADASTRO if d.chave == "razao_social").valor
    linha("OK", f"cadastro a lancar (ficticio): {cnpj} — {razao}")
    linha("OK", f"limiar de confianca: {LIMIAR_PADRAO} — abaixo disso o agente pede ajuda")

    try:
        primeira = rodada("1a passada", base, memoria, detalhado=True)
        titulo("2a passada — os mesmos 4 portais, agora com o mapa aprendido")
        segunda = rodada("2a passada", base, memoria, detalhado=False)
    finally:
        servidor.shutdown()

    titulo("resumo")
    aprovados = [r for r in primeira if r.ok]
    reprovados = [r for r in primeira if not r.ok]
    campos = sum(len(r.preenchidos) for r in primeira)
    pares1 = sum(r.pares_avaliados for r in primeira)
    pares2 = sum(r.pares_avaliados for r in segunda)
    linha("OK", f"{campos} campos preenchidos em 4 formularios diferentes, 0 seletor escrito a mao")
    linha("OK", f"1a passada: {pares1} pares pontuados | 2a passada: {pares2} (mapa aprendido)")
    ms1 = sum(r.ms for r in primeira if r.ok)
    ms2 = sum(r.ms for r in segunda if r.ok)
    linha("OK", f"3 portais aprendidos: {ms1:.0f} ms pensando -> {ms2:.0f} ms com o mapa")
    linha("OK", f"portais aprovados na conferencia pos-envio: {len(aprovados)} de 4")
    for r in reprovados:
        div = r.veredito.divergencias[0] if r.veredito and r.veredito.divergencias else None
        motivo = div.tipo if div else "sem confirmacao"
        linha("ERRO", f"{r.portal}: HTTP 200, dado errado — {motivo}")
    pend = sum(len(r.pendencias) for r in primeira)
    linha("OK", f"{pend} campo(s) devolvido(s) para humano em vez de chutados")
    cru(f"       mapas aprendidos em {SAIDA / 'mapas.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
