# -*- coding: utf-8 -*-
"""Superficie HTTP: overlay, API del contador, perfiles, configuración y copias."""

import json

import pytest

import app as app_module


@pytest.fixture
def api(sandbox, cliente_api):
    sandbox.sembrar({"Principal": 10, "Otro": 0}, activo="Principal")
    app_module.CONFIG["usuarios_permitidos"] = ["gigatester01"]
    return cliente_api


class TestOverlay:
    def test_sirve_el_overlay(self, api):
        respuesta = api.get("/")
        assert respuesta.status_code == 200
        assert b"#numero" in respuesta.data

    def test_ruta_overlay_es_equivalente(self, api):
        assert api.get("/overlay").status_code == 200

    def test_parametros_de_url_sobrescriben_el_estilo(self, api):
        respuesta = api.get("/?color=%23ff0000&size=200&prefijo=Muertes")
        cuerpo = respuesta.data.decode("utf-8")
        assert '"color": "#ff0000"' in cuerpo
        assert '"font_size": 200' in cuerpo
        assert '"prefijo": "Muertes"' in cuerpo

    def test_parametros_invalidos_se_ignoran(self, api):
        cuerpo = api.get("/?size=abc&color=javascript:x&horizontal=diagonal").data.decode(
            "utf-8"
        )
        assert '"font_size": 120' in cuerpo
        assert '"color": "#ffffff"' in cuerpo
        assert '"horizontal": "left"' in cuerpo


class TestApiCounter:
    def test_get(self, api):
        datos = api.get("/api/counter").get_json()
        assert datos == {"valor": 10, "perfil": "Principal"}

    def test_post_valor(self, api):
        datos = api.post("/api/counter", json={"valor": 50}).get_json()
        assert datos == {"valor": 50, "perfil": "Principal"}
        assert app_module.obtener_contador() == 50

    def test_post_delta(self, api):
        datos = api.post("/api/counter", json={"delta": 5}).get_json()
        assert datos["valor"] == 15

    def test_post_reset(self, api):
        datos = api.post("/api/counter", json={"accion": "reset"}).get_json()
        assert datos["valor"] == 0

    def test_post_reiniciar(self, api):
        datos = api.post("/api/counter", json={"action": "reiniciar"}).get_json()
        assert datos["valor"] == 0

    def test_delta_supera_el_maximo(self, api):
        app_module.CONFIG["max_cambio"] = 100
        respuesta = api.post("/api/counter", json={"delta": 5000})
        assert respuesta.status_code == 400
        assert "máximo" in respuesta.get_json()["error"]

    @pytest.mark.parametrize("cuerpo", [{"delta": "abc"}, {"valor": "abc"}])
    def test_valores_no_numericos(self, api, cuerpo):
        assert api.post("/api/counter", json=cuerpo).status_code == 400

    def test_cuerpo_vacio(self, api):
        respuesta = api.post("/api/counter", json={})
        assert respuesta.status_code == 400
        assert "delta" in respuesta.get_json()["error"]

    def test_acepta_formulario(self, api):
        datos = api.post("/api/counter", data={"valor": "7"}).get_json()
        assert datos["valor"] == 7


class TestApiProfiles:
    def test_get(self, api):
        datos = api.get("/api/profiles").get_json()
        assert datos["activo"] == "Principal"
        assert [p["nombre"] for p in datos["perfiles"]] == ["Principal", "Otro"]

    def test_crear(self, api):
        respuesta = api.post("/api/profiles", json={"nombre": "Nuevo"})
        assert respuesta.status_code == 200
        nombres = [p["nombre"] for p in respuesta.get_json()["perfiles"]]
        assert "Nuevo" in nombres

    def test_crear_con_contador_y_activar(self, api):
        api.post(
            "/api/profiles",
            json={"nombre": "Nuevo", "contador": 4, "activar": True},
        )
        assert app_module.perfil_actual() == "Nuevo"
        assert app_module.obtener_contador() == 4

    def test_cambiar(self, api):
        datos = api.post(
            "/api/profiles", json={"accion": "switch", "nombre": "otro"}
        ).get_json()
        assert datos["activo"] == "Otro"

    def test_cambiar_a_inexistente(self, api):
        respuesta = api.post(
            "/api/profiles", json={"accion": "switch", "nombre": "Nope"}
        )
        assert respuesta.status_code == 404

    def test_renombrar(self, api):
        api.post(
            "/api/profiles",
            json={"accion": "rename", "nombre": "Otro", "nuevo_nombre": "Tercero"},
        )
        assert "Tercero" in app_module.perfiles

    def test_borrar(self, api):
        api.post("/api/profiles", json={"accion": "delete", "nombre": "Otro"})
        assert "Otro" not in app_module.perfiles

    def test_borrar_el_activo(self, api):
        respuesta = api.post(
            "/api/profiles", json={"accion": "delete", "nombre": "Principal"}
        )
        assert respuesta.status_code == 400
        assert "perfil activo" in respuesta.get_json()["error"]

    def test_accion_desconocida(self, api):
        respuesta = api.post("/api/profiles", json={"accion": "explotar"})
        assert respuesta.status_code == 400
        assert "desconocida" in respuesta.get_json()["error"]

    def test_falta_el_nombre(self, api):
        assert api.post("/api/profiles", json={}).status_code == 400


class TestApiConfig:
    def test_get_oculta_los_secretos(self, api):
        app_module.CONFIG["api_token"] = "token-secreto"
        app_module.CONFIG["obs"]["password"] = "clave-obs"

        datos = api.get(
            "/api/config", headers={"X-API-Token": "token-secreto"}
        ).get_json()

        assert datos["api_token"] == ""
        assert datos["api_token_configurado"] is True
        assert datos["obs"]["password"] == ""
        assert datos["obs"]["password_configurada"] is True
        assert datos["version"] == 2
        assert datos["url_local"] == "http://127.0.0.1:5000"

    def test_post_aplica_y_persiste(self, api):
        respuesta = api.post(
            "/api/config",
            json={
                "chatroom_id": 123,
                "usuarios_permitidos": ["Nuevo"],
                "overlay": {"color": "#00ff00"},
            },
        )

        assert respuesta.status_code == 200
        datos = respuesta.get_json()
        assert datos["config"]["chatroom_id"] == 123
        assert datos["config"]["overlay"]["color"] == "#00ff00"
        assert datos["requiere_reinicio"] is False
        assert app_module.CONFIG["chatroom_id"] == 123

    def test_post_conserva_el_token_si_no_se_envia(self, api):
        app_module.CONFIG["api_token"] = "token-secreto"
        autorizado = {"X-API-Token": "token-secreto"}

        api.post("/api/config", json={"chatroom_id": 5}, headers=autorizado)

        assert app_module.CONFIG["api_token"] == "token-secreto"

    def test_post_permite_quitar_el_token(self, api):
        app_module.CONFIG["api_token"] = "token-secreto"
        autorizado = {"X-API-Token": "token-secreto"}

        api.post(
            "/api/config",
            json={"chatroom_id": 5, "quitar_api_token": True},
            headers=autorizado,
        )

        assert app_module.CONFIG["api_token"] == ""

    def test_post_detecta_reinicio_necesario(self, api):
        datos = api.post("/api/config", json={"chatroom_id": 5, "puerto": 6000}).get_json()
        assert datos["requiere_reinicio"] is True

    def test_post_config_invalida(self, api):
        respuesta = api.post("/api/config", json={"usuarios_permitidos": "no"})
        assert respuesta.status_code == 400

    def test_post_sin_json(self, api):
        respuesta = api.post(
            "/api/config", data="texto plano", content_type="text/plain"
        )
        assert respuesta.status_code == 400


class TestApiEstado:
    def test_devuelve_los_subsistemas(self, api):
        datos = api.get("/api/estado").get_json()
        assert set(datos) == {"chat_activo", "hotkeys_estado", "obs_estado"}
        assert datos["obs_estado"]["activo"] is False

    def test_chat_inactivo_sin_chatroom(self, api):
        assert api.get("/api/estado").get_json()["chat_activo"] is False

    def test_chat_activo_con_chatroom(self, api):
        app_module.CONFIG["chatroom_id"] = 42
        assert api.get("/api/estado").get_json()["chat_activo"] is True


class TestApiObs:
    def test_probar_con_exito(self, api, monkeypatch):
        monkeypatch.setattr(
            app_module, "probar_obs", lambda obs: {"version": "31.0"}
        )
        respuesta = api.post("/api/obs/probar", json={"host": "127.0.0.1"})
        assert respuesta.status_code == 200
        assert respuesta.get_json()["detalle"]["version"] == "31.0"

    def test_probar_con_error(self, api, monkeypatch):
        def falla(obs):
            raise RuntimeError("sin OBS")

        monkeypatch.setattr(app_module, "probar_obs", falla)
        respuesta = api.post("/api/obs/probar", json={})
        assert respuesta.status_code == 400
        assert "sin OBS" in respuesta.get_json()["error"]

    def test_aplicar_con_exito(self, api, monkeypatch):
        monkeypatch.setattr(
            app_module, "aplicar_obs", lambda obs: {"fuente": "Contador Kick"}
        )
        respuesta = api.post("/api/obs/aplicar", json={"obs": {"puerto": 4455}})
        assert respuesta.status_code == 200
        assert respuesta.get_json()["detalle"]["fuente"] == "Contador Kick"


class TestApiRespaldos:
    def test_exportar(self, api):
        respuesta = api.get("/api/exportar")

        assert respuesta.status_code == 200
        assert "attachment" in respuesta.headers["Content-Disposition"]
        datos = json.loads(respuesta.data.decode("utf-8"))
        assert datos["version"] == 2
        assert datos["perfiles"]["activo"] == "Principal"

    def test_importar(self, api):
        respuesta = api.post(
            "/api/importar",
            json={"perfiles": {"activo": "Importado", "perfiles": {"Importado": 7}}},
        )

        assert respuesta.status_code == 200
        resultado = respuesta.get_json()["resultado"]
        assert resultado["activo"] == "Importado"
        assert app_module.perfil_actual() == "Importado"
        assert app_module.obtener_contador() == 7

    def test_importar_archivo_invalido(self, api):
        assert api.post("/api/importar", json={}).status_code == 400

    def test_importar_config_invalida_da_400(self, api):
        respuesta = api.post(
            "/api/importar",
            json={"perfiles": {"A": 2}, "config": {"usuarios_permitidos": "no"}},
        )
        assert respuesta.status_code == 400
        assert "usuarios_permitidos" in respuesta.get_json()["error"]

    def test_importar_sin_json(self, api):
        respuesta = api.post(
            "/api/importar", data="x", content_type="text/plain"
        )
        assert respuesta.status_code == 400

    def test_listar_copias(self, api):
        app_module.crear_respaldo("inicio")
        datos = api.get("/api/copias").get_json()
        assert len(datos["copias"]) == 1

    def test_crear_copia(self, api):
        respuesta = api.post("/api/copias/crear")
        datos = respuesta.get_json()
        assert respuesta.status_code == 200
        assert datos["ok"] is True
        assert datos["nombre"].endswith(".json")

    def test_restaurar_copia(self, api):
        app_module.contador = 99
        app_module.perfiles["Principal"]["contador"] = 99
        nombre = app_module.crear_respaldo("inicio")

        app_module.contador = 0
        app_module.perfiles["Principal"]["contador"] = 0

        respuesta = api.post("/api/copias/restaurar", json={"nombre": nombre})
        assert respuesta.status_code == 200
        assert app_module.obtener_contador() == 99

    def test_restaurar_copia_inexistente(self, api):
        respuesta = api.post("/api/copias/restaurar", json={"nombre": "nada.json"})
        assert respuesta.status_code == 400


class TestAutorizacion:
    @pytest.mark.parametrize(
        "ruta",
        ["/api/counter", "/api/profiles", "/api/config", "/api/estado",
         "/api/exportar", "/api/copias"],
    )
    def test_pide_token_si_esta_configurado(self, api, ruta):
        app_module.CONFIG["api_token"] = "secreto"
        assert api.get(ruta).status_code == 401

    def test_rechaza_token_incorrecto(self, api):
        app_module.CONFIG["api_token"] = "secreto"
        respuesta = api.get("/api/counter", headers={"X-API-Token": "otro"})
        assert respuesta.status_code == 401

    def test_acepta_token_en_encabezado(self, api):
        app_module.CONFIG["api_token"] = "secreto"
        respuesta = api.get("/api/counter", headers={"X-API-Token": "secreto"})
        assert respuesta.status_code == 200

    def test_acepta_token_en_la_url(self, api):
        app_module.CONFIG["api_token"] = "secreto"
        assert api.get("/api/counter?token=secreto").status_code == 200

    def test_protege_las_rutas_de_escritura(self, api):
        app_module.CONFIG["api_token"] = "secreto"
        assert api.post("/api/counter", json={"delta": 1}).status_code == 401
        assert api.post("/api/config", json={}).status_code == 401
        assert api.post("/api/importar", json={}).status_code == 401
        assert api.post("/api/copias/crear").status_code == 401
        assert api.post("/api/obs/probar", json={}).status_code == 401
        assert api.post("/api/obs/aplicar", json={}).status_code == 401

    def test_sin_token_configurado_es_abierto(self, api):
        assert app_module.CONFIG["api_token"] == ""
        assert api.get("/api/counter").status_code == 200
        assert api.get("/api/counter", headers={"X-API-Token": "cualquiera"}).status_code == 200
