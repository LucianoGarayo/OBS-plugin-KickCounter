# -*- coding: utf-8 -*-
"""Comandos del chat de Kick: autorización y acciones."""

import json

import pytest

import app as app_module

EVENTO_CHAT = "App\\Events\\ChatMessageEvent"


def payload(usuario="gigatester01", contenido="!sumar", evento=EVENTO_CHAT, data=None):
    """Arma el mensaje que envía el WebSocket de Kick."""
    if data is None:
        data = json.dumps({"sender": {"username": usuario}, "content": contenido})
    return json.dumps({"event": evento, "data": data})


@pytest.fixture
def chat(sandbox):
    """Estado base: un usuario permitido y un perfil activo."""
    app_module.CONFIG["usuarios_permitidos"] = ["gigatester01"]
    app_module.CONFIG["max_cambio"] = 100000
    sandbox.sembrar({"Principal": 0, "Otro": 50}, activo="Principal")
    app_module.contador = 0
    return sandbox


class TestLeerCantidad:
    def test_sin_argumento_es_uno(self):
        assert app_module._leer_cantidad(["!sumar"]) == 1

    def test_toma_el_segundo_token(self):
        assert app_module._leer_cantidad(["!sumar", "7"]) == 7

    def test_usa_valor_absoluto(self):
        assert app_module._leer_cantidad(["!restar", "-7"]) == 7

    @pytest.mark.parametrize("token", ["abc", "1.5", ""])
    def test_argumento_invalido_es_uno(self, token):
        assert app_module._leer_cantidad(["!sumar", token]) == 1

    def test_cero_se_respeta(self):
        assert app_module._leer_cantidad(["!sumar", "0"]) == 0


class TestIgnorados:
    def test_evento_desconocido(self, chat):
        app_module.procesar_mensaje_chat(payload(evento="Otro\\Evento"))
        assert app_module.obtener_contador() == 0

    def test_json_invalido_no_lanza(self, chat):
        app_module.procesar_mensaje_chat("{no es json")
        assert app_module.obtener_contador() == 0

    def test_data_ausente_no_lanza(self, chat):
        app_module.procesar_mensaje_chat(
            json.dumps({"event": EVENTO_CHAT, "data": None})
        )
        assert app_module.obtener_contador() == 0

    def test_remitente_sin_username(self, chat):
        app_module.procesar_mensaje_chat(
            payload(data=json.dumps({"content": "!sumar"}))
        )
        assert app_module.obtener_contador() == 0

    @pytest.mark.parametrize("usuario", ["intruso", "", "GIGATESTER02"])
    def test_usuario_no_permitido(self, chat, usuario):
        app_module.procesar_mensaje_chat(payload(usuario=usuario, contenido="!sumar 50"))
        assert app_module.obtener_contador() == 0

    def test_usuario_permitido_sin_distinguir_mayusculas(self, chat):
        app_module.procesar_mensaje_chat(payload(usuario="GigaTester01"))
        assert app_module.obtener_contador() == 1

    def test_contenido_vacio(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="   "))
        assert app_module.obtener_contador() == 0

    def test_comando_desconocido(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!regalar 10"))
        assert app_module.obtener_contador() == 0


class TestSumarRestar:
    def test_sumar_uno(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!sumar"))
        assert app_module.obtener_contador() == 1

    def test_sumar_cantidad(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!sumar 5"))
        assert app_module.obtener_contador() == 5

    def test_sumar_respeta_max_cambio(self, chat):
        app_module.CONFIG["max_cambio"] = 3
        app_module.procesar_mensaje_chat(payload(contenido="!sumar 999"))
        assert app_module.obtener_contador() == 3

    def test_sumar_ignora_el_signo_del_argumento(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!sumar -4"))
        assert app_module.obtener_contador() == 4

    def test_sumar_cero_no_cambia(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!sumar 0"))
        assert app_module.obtener_contador() == 0

    def test_restar_uno(self, chat):
        app_module.contador = 10
        app_module.perfiles["Principal"]["contador"] = 10
        app_module.procesar_mensaje_chat(payload(contenido="!restar"))
        assert app_module.obtener_contador() == 9

    def test_restar_cantidad(self, chat):
        app_module.contador = 10
        app_module.perfiles["Principal"]["contador"] = 10
        app_module.procesar_mensaje_chat(payload(contenido="!restar 4"))
        assert app_module.obtener_contador() == 6

    def test_comando_en_mayusculas(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!SUMAR 2"))
        assert app_module.obtener_contador() == 2


class TestNsetReset:
    def test_nset_establece_el_valor(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!nset 42"))
        assert app_module.obtener_contador() == 42

    def test_nset_negativo(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!nset -8"))
        assert app_module.obtener_contador() == -8

    def test_nset_negativo_bloqueado(self, chat):
        app_module.CONFIG["permitir_negativos"] = False
        app_module.procesar_mensaje_chat(payload(contenido="!nset -8"))
        assert app_module.obtener_contador() == 0

    def test_nset_sin_valor(self, chat):
        app_module.contador = 5
        app_module.procesar_mensaje_chat(payload(contenido="!nset"))
        assert app_module.obtener_contador() == 5

    def test_nset_no_numerico(self, chat):
        app_module.contador = 5
        app_module.procesar_mensaje_chat(payload(contenido="!nset abc"))
        assert app_module.obtener_contador() == 5

    def test_reset(self, chat):
        app_module.contador = 77
        app_module.perfiles["Principal"]["contador"] = 77
        app_module.procesar_mensaje_chat(payload(contenido="!reset"))
        assert app_module.obtener_contador() == 0


class TestPerfilPorChat:
    def test_cambia_de_perfil(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!perfil Otro"))

        assert app_module.perfil_actual() == "Otro"
        assert app_module.obtener_contador() == 50

    def test_no_distingue_mayusculas(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!PERFIL otro"))
        assert app_module.perfil_actual() == "Otro"

    def test_perfil_inexistente_no_cambia(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!perfil Fantasma"))
        assert app_module.perfil_actual() == "Principal"

    def test_sin_nombre_no_cambia(self, chat):
        app_module.procesar_mensaje_chat(payload(contenido="!perfil"))
        assert app_module.perfil_actual() == "Principal"
