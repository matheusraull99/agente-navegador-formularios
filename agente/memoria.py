# -*- coding: utf-8 -*-
"""Aprender o portal uma vez e não pensar de novo.

O mapeamento campo->dado que foi CONFIRMADO pela verificação pós-envio é salvo
com uma impressão digital do formulário (nomes dos campos). Na próxima execução,
se a impressão bate, o agente aplica o mapa direto: determinístico e rápido.
Se o portal mexeu no formulário, a impressão muda e o agente volta a raciocinar.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .campos import Campo


def impressao(campos: list[Campo]) -> str:
    """Impressão digital do formulário: nomes + tipos dos campos, ordenados."""
    base = "|".join(sorted(f"{c.nome}:{c.tipo}" for c in campos))
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:12]


class Memoria:
    """Mapas aprendidos por portal, persistidos em JSON."""

    def __init__(self, caminho: Path | str) -> None:
        self.caminho = Path(caminho)
        self.dados: dict[str, dict] = {}
        if self.caminho.exists():
            self.dados = json.loads(self.caminho.read_text(encoding="utf-8"))

    def obter(self, portal: str, campos: list[Campo]) -> dict[str, str] | None:
        """Mapa aprendido para este portal, só se a impressão do form bater."""
        registro = self.dados.get(portal)
        if not registro:
            return None
        if registro.get("impressao") != impressao(campos):
            return None
        return dict(registro.get("mapa", {}))

    def motivo_invalidacao(self, portal: str, campos: list[Campo]) -> str:
        registro = self.dados.get(portal)
        if not registro:
            return "portal nunca visto"
        if registro.get("impressao") != impressao(campos):
            return "formulario mudou (impressao diferente)"
        return ""

    def guardar(self, portal: str, campos: list[Campo], mapa: dict[str, str]) -> None:
        """Salva o mapa confirmado. Só chame depois da verificação pós-envio passar."""
        self.dados[portal] = {"impressao": impressao(campos), "mapa": dict(mapa)}
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.caminho.write_text(
            json.dumps(self.dados, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )

    def esquecer(self, portal: str) -> None:
        self.dados.pop(portal, None)
