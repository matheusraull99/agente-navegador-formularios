# -*- coding: utf-8 -*-
"""O cadastro fictício que precisa ser lançado nos quatro portais.

Um único dicionário de dados canônicos: o mesmo conteúdo, os vários nomes pelos
quais os portais chamam cada coisa. Nenhum dado real — empresa e CNPJ inventados.
"""

from __future__ import annotations

from .casamento import Dado

CADASTRO = [
    Dado(
        chave="cnpj",
        valor="12.345.678/0001-90",
        termos=("cnpj", "cnpj emitente", "documento", "documento emitente", "cnpj empresa"),
        exclui=("tomador", "destinatario"),
    ),
    Dado(
        chave="razao_social",
        valor="Comercial Aurora Distribuidora Ltda",
        termos=("razao social", "razao social emitente", "nome empresarial", "empresa"),
        exclui=("tomador", "destinatario"),
    ),
    Dado(
        chave="valor",
        valor="1234,56",
        termos=("valor", "valor total", "valor r", "valor operacao", "valor documento"),
    ),
    Dado(
        chave="uf",
        valor="SP",
        termos=("uf", "unidade federacao", "estado", "sigla uf"),
    ),
    Dado(
        chave="data_emissao",
        valor="2026-12-03",
        termos=("data emissao", "data documento", "data"),
    ),
    Dado(
        chave="tipo_operacao",
        valor="servico",
        termos=("tipo operacao", "natureza operacao", "tipo"),
    ),
    Dado(
        chave="cnpj_tomador",
        valor="98.765.432/0001-10",
        termos=("cnpj tomador", "documento tomador", "tomador"),
        exclui=("emitente",),
    ),
]
