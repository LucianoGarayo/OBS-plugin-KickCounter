# -*- coding: utf-8 -*-
"""Transporte realtime de Kick (Centrifugo): negociación y marcos."""

import json
import uuid

import pytest

import app as app_module

EVENTO = "App\\Events\\ChatMessageEvent"


class WSFalso:
    def __init__(self):
        self.enviados = []

    def send(self, datos):
        self.enviados.append(json.loads(datos))


def publicacion(chatroom_id=99, usuario="gigatester01", contenido="!sumar"):
    datos = json.dumps({"sender": {"username": usuario}, "content": contenido})
    return {
        "push": {
            "channel": "chatrooms.%s.v2" % chatroom_id,
            "pub": {"data": {"event": EVENTO, "data": datos}},
        }
    }


@pytest.fixture
def chat(sandbox):
    app_module.CONFIG["usuarios_permitidos"] = ["gigatester01"]
    app_module.CONFIG["max_cambio"] = 100000
    sandbox.sembrar({"Principal": 0}, activo="Principal")
    app_module.contador = 0
    return sandbox


class TestNegociacion:
    def _instalar(self, monkeypatch, respuestas):
        def falso(ruta, datos, timeout=15):
            valor = respuestas[ruta]
            if isinstance(valor, Exception):
                raise valor
            return valor

        monkeypatch.setattr(app_module, "_post_json_kick", falso)

    def test_elige_centrifugo(self, monkeypatch):
        self._instalar(
            monkeypatch,
            {
                "/connection": {
                    "data": {
                        "connections": [
                            {
                                "provider": "pusher",
                                "credentials": {"app_key": "x", "cluster": "us2"},
                            },
                            {
                                "provider": "centrifugo",
                                "credentials": {"url": "wss://real"},
                            },
                        ]
                    }
                },
                "/auth/connection": {"data": {"token": "tok"}},
            },
        )

        url, token, cliente_id = app_module._negociar_realtime()

        assert url == "wss://real"
        assert token == "tok"
        uuid.UUID(cliente_id)  # es un UUID válido

    def test_pide_ambos_proveedores(self, monkeypatch):
        capturado = {}

        def falso(ruta, datos, timeout=15):
            capturado[ruta] = datos
            if ruta == "/connection":
                return {
                    "data": {
                        "connections": [
                            {
                                "provider": "centrifugo",
                                "credentials": {"url": "wss://real"},
                            }
                        ]
                    }
                }
            return {"data": {"token": "tok"}}

        monkeypatch.setattr(app_module, "_post_json_kick", falso)

        app_module._negociar_realtime()

        proveedores = [
            p["provider"]
            for p in capturado["/connection"]["capabilities"]["accepted_providers"]
        ]
        assert proveedores == ["pusher", "centrifugo"]

    def test_sin_centrifugo_falla(self, monkeypatch):
        self._instalar(
            monkeypatch,
            {
                "/connection": {
                    "data": {
                        "connections": [
                            {
                                "provider": "pusher",
                                "credentials": {"app_key": "x", "cluster": "us2"},
                            }
                        ]
                    }
                }
            },
        )

        with pytest.raises(RuntimeError, match="Centrifugo"):
            app_module._negociar_realtime()

    def test_sin_url_falla(self, monkeypatch):
        self._instalar(
            monkeypatch,
            {
                "/connection": {
                    "data": {
                        "connections": [
                            {"provider": "centrifugo", "credentials": {}}
                        ]
                    }
                }
            },
        )

        with pytest.raises(RuntimeError, match="URL"):
            app_module._negociar_realtime()

    def test_token_faltante(self, monkeypatch):
        self._instalar(monkeypatch, {"/auth/connection": {"data": {}}})

        with pytest.raises(RuntimeError, match="token"):
            app_module._token_realtime("id")

    def test_error_de_red_se_propaga(self, monkeypatch):
        self._instalar(monkeypatch, {"/connection": OSError("sin red")})

        with pytest.raises(OSError):
            app_module._negociar_realtime()


class TestPartirMarcos:
    def test_varios_marcos_en_un_frame(self):
        texto = '{"id":2,"subscribe":{}}\n{"id":3,"subscribe":{}}'
        assert list(app_module._partir_marcos(texto)) == [
            {"id": 2, "subscribe": {}},
            {"id": 3, "subscribe": {}},
        ]

    @pytest.mark.parametrize("texto", ["", None, "\n\n", "   \n  "])
    def test_vacio(self, texto):
        assert list(app_module._partir_marcos(texto)) == []

    def test_linea_ilegible_no_corta_el_resto(self):
        assert list(app_module._partir_marcos("basura\n{\"id\":1}")) == [{"id": 1}]


class TestExtraerMensaje:
    def test_publicacion_del_chatroom(self):
        marco = publicacion(chatroom_id=99)
        mensaje = app_module._extraer_mensaje_chat(marco, 99)

        assert mensaje is not None
        datos = json.loads(mensaje)
        assert datos["event"] == EVENTO
        assert json.loads(datos["data"])["content"] == "!sumar"

    def test_otro_canal_se_ignora(self):
        assert app_module._extraer_mensaje_chat(publicacion(99), 100) is None

    def test_push_sin_datos(self):
        marco = {"push": {"channel": "chatrooms.99.v2", "pub": {}}}
        assert app_module._extraer_mensaje_chat(marco, 99) is None

    def test_datos_que_no_son_objeto(self):
        marco = {"push": {"channel": "chatrooms.99.v2", "pub": {"data": "x"}}}
        assert app_module._extraer_mensaje_chat(marco, 99) is None


class TestProcesarMarco:
    def test_ping_responde_pong(self):
        ws = WSFalso()
        assert app_module._procesar_marco_realtime(ws, {}, 99) == "ping"
        assert ws.enviados == [{}]

    def test_connect_se_suscribe(self):
        ws = WSFalso()
        assert app_module._procesar_marco_realtime(ws, {"id": 1, "connect": {}}, 99) == "connect"
        assert ws.enviados == [
            {"id": 2, "subscribe": {"channel": "chatrooms.99.v2"}}
        ]

    def test_subscribe_confirma(self):
        ws = WSFalso()
        assert app_module._procesar_marco_realtime(ws, {"id": 2, "subscribe": {}}, 99) == "subscribe"
        assert ws.enviados == []

    def test_refresh_pide_token_nuevo(self):
        ws = WSFalso()
        tipo = app_module._procesar_marco_realtime(
            ws, {"id": 7, "refresh": {}}, 99, token_nuevo=lambda: "nuevo"
        )

        assert tipo == "refresh"
        assert ws.enviados == [{"id": 7, "refresh": {"token": "nuevo"}}]

    def test_marco_desconocido(self):
        ws = WSFalso()
        assert app_module._procesar_marco_realtime(ws, {"id": 9}, 99) == "otro"
        assert app_module._procesar_marco_realtime(ws, ["x"], 99) == "otro"

    def test_push_ejecuta_el_comando(self, chat):
        ws = WSFalso()
        tipo = app_module._procesar_marco_realtime(ws, publicacion(), 99)

        assert tipo == "push"
        assert app_module.obtener_contador() == 1

    def test_push_de_otro_canal_no_cambia(self, chat):
        app_module._procesar_marco_realtime(WSFalso(), publicacion(99), 100)
        assert app_module.obtener_contador() == 0
