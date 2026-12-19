"""Un proveedor del modelo que falla a pedido: servidor HTTP local que imita a OpenAI y Anthropic.

Los tests usan los SDK reales apuntados aquí (`OPENAI_BASE_URL`, `ANTHROPIC_BASE_URL`), así que
se prueba el camino completo (SDK → excepción → respaldo) sin llamar a la API real.
"""

from __future__ import annotations

import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# modo → (código HTTP, cuerpo OpenAI, cuerpo Anthropic). "colgado" no responde a tiempo y
# "formato" responde 200 con un texto que no calza con el esquema.
ERRORES: dict[str, tuple[int, dict, dict]] = {
    "429": (429, {"error": {"message": "Rate limit reached", "type": "requests",
                            "code": "rate_limit_exceeded"}},
            {"type": "error", "error": {"type": "rate_limit_error", "message": "rate"}}),
    "sin_saldo": (429, {"error": {"message": "You exceeded your current quota",
                                  "type": "insufficient_quota", "code": "insufficient_quota"}},
                  {"type": "error", "error": {"type": "invalid_request_error",
                                              "message": "Your credit balance is too low"}}),
    "500": (500, {"error": {"message": "server error", "type": "server_error"}},
            {"type": "error", "error": {"type": "api_error", "message": "boom"}}),
    "503": (503, {"error": {"message": "overloaded", "type": "server_error"}},
            {"type": "error", "error": {"type": "overloaded_error", "message": "busy"}}),
    "401": (401, {"error": {"message": "Incorrect API key provided: sk-inva***",
                            "type": "invalid_request_error", "code": "invalid_api_key"}},
            {"type": "error", "error": {"type": "authentication_error",
                                        "message": "invalid x-api-key"}}),
}

RESPUESTA_OPENAI_MALA = {
    "id": "resp_1", "object": "response", "created_at": 0, "model": "falso", "status": "completed",
    "output": [{"type": "message", "id": "msg_1", "role": "assistant", "status": "completed",
                "content": [{"type": "output_text", "text": "esto no es JSON",
                             "annotations": []}]}],
    "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
}
RESPUESTA_ANTHROPIC_MALA = {
    "id": "msg_1", "type": "message", "role": "assistant", "model": "falso",
    "content": [{"type": "text", "text": "esto no es JSON"}], "stop_reason": "end_turn",
    "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
}
ESPERA_COLGADO_S = 3.0


class ProveedorCaido:
    """`modo` se puede cambiar entre requests; `pedidos` cuenta cuántos llegaron."""

    def __init__(self, modo: str) -> None:
        self.modo = modo
        self.pedidos = 0
        dueño = self

        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *_: object) -> None:
                return

            def do_POST(self) -> None:  # noqa: N802 - nombre del stdlib
                dueño.pedidos += 1
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                anthropic = self.path.endswith("/messages")
                if dueño.modo == "colgado":
                    time.sleep(ESPERA_COLGADO_S)
                    codigo, cuerpo = 200, {}
                elif dueño.modo == "formato":
                    codigo = 200
                    cuerpo = RESPUESTA_ANTHROPIC_MALA if anthropic else RESPUESTA_OPENAI_MALA
                else:
                    codigo, openai_, anthropic_ = ERRORES[dueño.modo]
                    cuerpo = anthropic_ if anthropic else openai_
                datos = json.dumps(cuerpo).encode()
                try:
                    self.send_response(codigo)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(datos)))
                    self.end_headers()
                    self.wfile.write(datos)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # el cliente ya se fue por timeout

        self._servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        self._servidor.daemon_threads = True
        self.url = f"http://127.0.0.1:{self._servidor.server_address[1]}"
        threading.Thread(target=self._servidor.serve_forever, daemon=True).start()

    def cerrar(self) -> None:
        self._servidor.shutdown()
        self._servidor.server_close()


def puerto_cerrado() -> str:
    """URL a la que nadie escucha: conexión rechazada al instante."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    return f"http://127.0.0.1:{puerto}"
