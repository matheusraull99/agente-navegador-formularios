# -*- coding: utf-8 -*-
"""Quatro portais-mock com o MESMO objetivo e formulários diferentes.

Tudo fictício. Só ``http.server`` da biblioteca padrão. O ponto é que os quatro
pedem o mesmo cadastro e nenhum deles se parece com o outro:

* ``alfa``  — rótulos diretos, campo de CNPJ que aceita pontuação.
* ``beta``  — ordem trocada, CNPJ com ``maxlength=14`` (só dígitos), UF em ``select``.
* ``gama``  — sem ``<label>`` (só ``aria-label``) e com campo CONDICIONAL: escolher
  "Prestação de serviço" faz aparecer o CNPJ do tomador.
* ``delta`` — máscara no CNPJ, um campo que não corresponde a nada do cadastro
  (para o agente pedir ajuda) e um servidor que TRUNCA a razão social em 20
  caracteres devolvendo HTTP 200 — a divergência que só a conferência pega.
"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

CABECA = """<!doctype html><html lang="pt-br"><head><meta charset="utf-8">
<title>{titulo}</title></head><body><h1>{titulo}</h1>
<form method="post" action="/{portal}/enviar">"""

RODAPE = """<button type="submit">Enviar</button></form>
<script>
document.querySelectorAll('select[data-condicional]').forEach(function (s) {
  s.addEventListener('change', function () {
    var opt = s.options[s.selectedIndex];
    var alvo = opt && opt.getAttribute('data-revela');
    document.querySelectorAll('[data-bloco]').forEach(function (b) {
      if (b.getAttribute('data-bloco') === alvo) { b.removeAttribute('hidden'); }
    });
  });
});
</script></body></html>"""

UFS = ["AC", "BA", "MG", "PR", "RJ", "RS", "SC", "SP"]

FORMULARIOS = {
    "alfa": """
<div><label for="a1">Razao Social</label>
<input id="a1" name="razao_social" maxlength="60"></div>
<div><label for="a2">CNPJ</label>
<input id="a2" name="cnpj" maxlength="18"></div>
<div><label for="a3">Valor (R$)</label>
<input id="a3" name="valor"></div>
<div><label for="a4">UF</label>
<input id="a4" name="uf" maxlength="2"></div>
<div><label for="a5">Data de emissao</label>
<input id="a5" name="data_emissao" type="date"></div>
""",
    "beta": """
<div><label for="b1">Data do documento</label>
<input id="b1" name="dt_doc" type="date"></div>
<div><label for="b2">CNPJ do emitente</label>
<input id="b2" name="doc_emit" maxlength="14" data-formato="digitos"></div>
<div><label for="b3">Nome empresarial</label>
<input id="b3" name="nm_empresarial" maxlength="60"></div>
<div><label for="b4">Unidade da Federacao</label>
<select id="b4" name="uf_sigla">__UFS__</select></div>
<div><label for="b5">Valor total</label>
<input id="b5" name="vl_total"></div>
""",
    "gama": """
<div><select id="g1" name="tp_oper" aria-label="Tipo de operacao" data-condicional="1">
<option value="">Selecione</option>
<option value="mercadoria">Circulacao de mercadoria</option>
<option value="servico" data-revela="tomador">Prestacao de servico</option>
</select></div>
<div><input id="g2" name="doc" aria-label="Documento" placeholder="somente numeros"
 data-formato="digitos" maxlength="14"></div>
<div><input id="g3" name="rz_emit" aria-label="Razao social do emitente" maxlength="60"></div>
<div><input id="g4" name="vlr" aria-label="Valor da operacao"></div>
<div><input id="g5" name="dt_emis" type="date" aria-label="Data de emissao"></div>
<div data-bloco="tomador" hidden>
<label for="g6">CNPJ do tomador</label>
<input id="g6" name="doc_tomador" maxlength="18"></div>
""",
    "delta": """
<div><label for="d1">Empresa</label>
<input id="d1" name="empresa" maxlength="60"></div>
<div><label for="d2">CNPJ</label>
<input id="d2" name="cnpj_masc" maxlength="18" data-mascara="##.###.###/####-##"></div>
<div><label for="d3">Valor</label>
<input id="d3" name="valor_doc"></div>
<div><label for="d4">Data</label>
<input id="d4" name="data_doc" type="date"></div>
<div><label for="d5">Codigo do documento no convenio</label>
<input id="d5" name="cod_doc_convenio" maxlength="8"></div>
""",
}

TITULOS = {
    "alfa": "Portal Alfa - cadastro de documento fiscal",
    "beta": "Portal Beta - lancamento de documento",
    "gama": "Portal Gama - declaracao de operacao",
    "delta": "Portal Delta - registro de documento",
}


def html_formulario(portal: str) -> str:
    corpo = FORMULARIOS[portal]
    if "__UFS__" in corpo:
        opcoes = "".join(f'<option value="{u}">{u}</option>' for u in UFS)
        corpo = corpo.replace("__UFS__", '<option value="">--</option>' + opcoes)
    return CABECA.format(titulo=TITULOS[portal], portal=portal) + corpo + RODAPE


def gravar(portal: str, enviado: dict[str, str]) -> dict[str, str]:
    """Regra de gravação de cada portal. Delta trunca a razão social em 20 chars."""
    gravado = dict(enviado)
    if portal == "delta":
        gravado["empresa"] = enviado.get("empresa", "")[:20].upper()
    return gravado


def html_confirmacao(portal: str, gravado: dict[str, str]) -> str:
    linhas = "".join(
        f'<li><b>{k}</b>: <span data-gravado="{k}">{v}</span></li>' for k, v in gravado.items()
    )
    return (
        f'<!doctype html><html lang="pt-br"><head><meta charset="utf-8">'
        f"<title>{TITULOS[portal]}</title></head><body>"
        f'<h1 data-confirmacao="1">Protocolo registrado com sucesso</h1>'
        f"<ul>{linhas}</ul></body></html>"
    )


class Handler(BaseHTTPRequestHandler):
    """Serve os formulários e as confirmações. Sem log no terminal."""

    def log_message(self, *args) -> None:  # silêncio: o log do demo é o que importa
        return

    def _responder(self, corpo: str, status: int = 200) -> None:
        dados = corpo.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self) -> None:
        portal = self.path.strip("/")
        if portal in FORMULARIOS:
            self._responder(html_formulario(portal))
        else:
            self._responder("<h1>404</h1>", 404)

    def do_POST(self) -> None:
        partes = self.path.strip("/").split("/")
        if len(partes) != 2 or partes[0] not in FORMULARIOS or partes[1] != "enviar":
            self._responder("<h1>404</h1>", 404)
            return
        portal = partes[0]
        tamanho = int(self.headers.get("Content-Length", "0"))
        bruto = self.rfile.read(tamanho).decode("utf-8")
        enviado = {k: v[0] for k, v in parse_qs(bruto, keep_blank_values=True).items()}
        if portal == "gama" and enviado.get("tp_oper") == "servico":
            if not enviado.get("doc_tomador"):
                self._responder("<h1>Erro: CNPJ do tomador obrigatorio</h1>", 200)
                return
        self._responder(html_confirmacao(portal, gravar(portal, enviado)))


def iniciar(porta: int = 0) -> tuple[ThreadingHTTPServer, str]:
    """Sobe o servidor numa thread e devolve (servidor, url base)."""
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), Handler)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    return servidor, f"http://127.0.0.1:{servidor.server_address[1]}"
