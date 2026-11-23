# -*- coding: utf-8 -*-
"""Normalización y validación de configuración."""

import copy

import pytest

import app as app_module


# -------------------------------------------------
# Conversores básicos
# -------------------------------------------------
class TestEntero:
    @pytest.mark.parametrize("valor,esperado", [("12", 12), (3.9, 3), (None, 7), ("x", 7)])
    def test_convierte_o_usa_defecto(self, valor, esperado):
        assert app_module._entero(valor, 7) == esperado

    def test_ignora_booleanos(self):
        # True es un int en Python; la configuración no debe aceptarlo como 1.
        assert app_module._entero(True, 5) == 5
        assert app_module._entero(False, 5) == 5

    def test_aplica_limites(self):
        assert app_module._entero(1, 0, minimo=8) == 8
        assert app_module._entero(5000, 0, maximo=1000) == 1000
        assert app_module._entero(50, 0, minimo=8, maximo=1000) == 50


class TestBooleano:
    @pytest.mark.parametrize(
        "valor", ["1", "true", "TRUE", " si ", "sí", "yes", "on"]
    )
    def test_verdaderos(self, valor):
        assert app_module._booleano(valor, False) is True

    @pytest.mark.parametrize("valor", ["0", "false", "no", "off", "  OFF "])
    def test_falsos(self, valor):
        assert app_module._booleano(valor, True) is False

    def test_numeros(self):
        assert app_module._booleano(1.0, False) is True
        assert app_module._booleano(0, True) is False

    def test_desconocido_usa_defecto(self):
        assert app_module._booleano("quizas", True) is True
        assert app_module._booleano(None, False) is False


class TestTexto:
    def test_trunca_al_maximo(self):
        assert app_module._texto("x" * 80, maximo=10) == "x" * 10

    def test_none_devuelve_defecto(self):
        assert app_module._texto(None, "base") == "base"


class TestColorValido:
    @pytest.mark.parametrize(
        "valor",
        ["#fff", "#ffffff", "#12345678", "rgba(0, 0, 0, 0.5)", "rgb(1,2,3)",
         "hsl(120, 50%, 50%)", "transparent", "red"],
    )
    def test_acepta_colores_css(self, valor):
        assert app_module._color_valido(valor) is True

    @pytest.mark.parametrize(
        "valor", [None, "", "javascript:alert(1)", "url(x)", "#ff", " "]
    )
    def test_rechaza_lo_invalido(self, valor):
        assert app_module._color_valido(valor) is False


class TestNombrePerfil:
    def test_colapsa_espacios_y_recorta(self):
        assert app_module._normalizar_nombre_perfil("  Mi   Juego  ") == "Mi Juego"

    def test_limita_a_40_caracteres(self):
        assert len(app_module._normalizar_nombre_perfil("a" * 100)) == 40

    def test_vacio(self):
        assert app_module._normalizar_nombre_perfil(None) == ""
        assert app_module._normalizar_nombre_perfil("   ") == ""


# -------------------------------------------------
# Secciones de configuración
# -------------------------------------------------
class TestNormalizarOverlay:
    def test_no_dict_devuelve_base(self):
        base = app_module.CONFIG_POR_DEFECTO["overlay"]
        assert app_module._normalizar_overlay("nada") == base

    def test_aplica_valores_validos(self):
        overlay = app_module._normalizar_overlay(
            {
                "color": "#ff0000",
                "contorno": "#00ff00",
                "fondo": "#000000",
                "font_size": 200,
                "font_family": "Impact",
                "prefijo": "Muertes: ",
                "sufijo": " pts",
                "separador_miles": False,
                "animacion": False,
                "horizontal": "CENTER",
                "vertical": "Bottom",
            }
        )
        assert overlay["color"] == "#ff0000"
        assert overlay["contorno"] == "#00ff00"
        assert overlay["fondo"] == "#000000"
        assert overlay["font_size"] == 200
        assert overlay["font_family"] == "Impact"
        assert overlay["prefijo"] == "Muertes: "
        assert overlay["sufijo"] == " pts"
        assert overlay["separador_miles"] is False
        assert overlay["animacion"] is False
        assert overlay["horizontal"] == "center"
        assert overlay["vertical"] == "bottom"

    def test_ignora_colores_invalidos(self):
        overlay = app_module._normalizar_overlay({"color": "javascript:alert(1)"})
        assert overlay["color"] == "#ffffff"

    def test_limita_el_tamano(self):
        assert app_module._normalizar_overlay({"font_size": 5000})["font_size"] == 1000
        assert app_module._normalizar_overlay({"font_size": 1})["font_size"] == 8

    def test_trunca_prefijo_y_sufijo(self):
        overlay = app_module._normalizar_overlay(
            {"prefijo": "p" * 80, "sufijo": "s" * 80}
        )
        assert len(overlay["prefijo"]) == 50
        assert len(overlay["sufijo"]) == 50

    def test_ignora_alineaciones_desconocidas(self):
        overlay = app_module._normalizar_overlay(
            {"horizontal": "diagonal", "vertical": "arriba"}
        )
        assert overlay["horizontal"] == "left"
        assert overlay["vertical"] == "top"

    def test_no_muta_la_base(self):
        app_module._normalizar_overlay({"color": "#ff0000"})
        assert app_module.CONFIG_POR_DEFECTO["overlay"]["color"] == "#ffffff"


class TestNormalizarHotkeys:
    def test_limites_de_cantidad(self):
        assert app_module._normalizar_hotkeys({"cantidad": 0})["cantidad"] == 1
        assert app_module._normalizar_hotkeys({"cantidad": 999999})["cantidad"] == 100000

    def test_limpia_combinaciones(self):
        hotkeys = app_module._normalizar_hotkeys(
            {"activo": "si", "sumar": "  <ctrl>+<alt>+up  "}
        )
        assert hotkeys["activo"] is True
        assert hotkeys["sumar"] == "<ctrl>+<alt>+up"


class TestNormalizarObs:
    def test_limita_puerto(self):
        assert app_module._normalizar_obs({"puerto": 0})["puerto"] == 1
        assert app_module._normalizar_obs({"puerto": 99999})["puerto"] == 65535

    def test_host_y_fuente_vacios_usan_defecto(self):
        obs = app_module._normalizar_obs({"host": "   ", "fuente": ""})
        assert obs["host"] == "127.0.0.1"
        assert obs["fuente"] == "Contador Kick"

    def test_limita_ancho_y_alto(self):
        obs = app_module._normalizar_obs({"ancho": 1, "alto": 99999})
        assert obs["ancho"] == 16
        assert obs["alto"] == 4320


class TestNormalizarCopias:
    def test_limites(self):
        assert app_module._normalizar_copias({"maximo": 0})["maximo"] == 1
        assert app_module._normalizar_copias({"maximo": 500})["maximo"] == 200


# -------------------------------------------------
# Configuración completa
# -------------------------------------------------
class TestNormalizarConfigDatos:
    def test_rechaza_lo_que_no_es_objeto(self):
        with pytest.raises(app_module.ConfigError):
            app_module._normalizar_config_datos([])

    def test_rechaza_usuarios_que_no_son_lista(self):
        with pytest.raises(app_module.ConfigError):
            app_module._normalizar_config_datos({"usuarios_permitidos": "gigatester01"})

    def test_normaliza_usuarios(self):
        config, _ = app_module._normalizar_config_datos(
            {"usuarios_permitidos": ["GigaTester01", "  Licaon465  ", "", "   "]}
        )
        assert config["usuarios_permitidos"] == ["gigatester01", "licaon465"]

    def test_vacio_produce_los_valores_por_defecto(self):
        config, aviso = app_module._normalizar_config_datos({})
        assert aviso == ""
        assert config["chatroom_id"] is None
        assert config["channel"] == ""
        assert config["host"] == "127.0.0.1"
        assert config["puerto"] == 5000
        assert config["permitir_negativos"] is True
        assert config["max_cambio"] == 100000
        assert config["perfil_inicial"] == "Principal"
        assert config["chat_activo"] is False

    @pytest.mark.parametrize("valor", ["", "abc", 0, -5, None])
    def test_chatroom_invalido_queda_en_none(self, valor):
        config, _ = app_module._normalizar_config_datos({"chatroom_id": valor})
        assert config["chatroom_id"] is None
        assert config["chat_activo"] is False

    def test_chatroom_valido_activa_el_chat(self):
        config, _ = app_module._normalizar_config_datos({"chatroom_id": "98636290"})
        assert config["chatroom_id"] == 98636290
        assert config["chat_activo"] is True

    def test_canal_quita_arroba(self):
        config, _ = app_module._normalizar_config_datos({"channel": "@MiCanal"})
        assert config["channel"] == "MiCanal"

    def test_no_resuelve_el_canal_si_no_se_pide(self, sin_red):
        app_module._normalizar_config_datos({"channel": "micanal"})
        assert sin_red == []

    def test_resuelve_el_canal_cuando_se_pide(self, resolver_canal):
        resolver_canal(555)
        config, aviso = app_module._normalizar_config_datos(
            {"channel": "micanal"}, resolver_canal=True
        )
        assert config["chatroom_id"] == 555
        assert config["chat_activo"] is True
        assert aviso == ""

    def test_fallo_al_resolver_conserva_el_aviso(self, sin_red):
        config, aviso = app_module._normalizar_config_datos(
            {"channel": "micanal"}, resolver_canal=True
        )
        assert sin_red == ["micanal"]
        assert config["chatroom_id"] is None
        assert config["chat_activo"] is False
        assert "deshabilitada" in aviso

    def test_no_resuelve_si_ya_hay_chatroom(self, resolver_canal):
        resolver_canal(999)
        config, _ = app_module._normalizar_config_datos(
            {"channel": "micanal", "chatroom_id": 42}, resolver_canal=True
        )
        # Si hubiera resuelto el canal, el valor sería 999.
        assert config["chatroom_id"] == 42

    def test_max_cambio_minimo_uno(self):
        config, _ = app_module._normalizar_config_datos({"max_cambio": 0})
        assert config["max_cambio"] == 1

    def test_perfil_inicial_se_normaliza(self):
        config, _ = app_module._normalizar_config_datos(
            {"perfil_inicial": "   Mi    Juego  "}
        )
        assert config["perfil_inicial"] == "Mi Juego"

    def test_perfil_inicial_vacio_usa_principal(self):
        config, _ = app_module._normalizar_config_datos({"perfil_inicial": "   "})
        assert config["perfil_inicial"] == "Principal"


class TestConfigSerializable:
    def test_solo_incluye_claves_conocidas(self):
        datos = app_module._config_serializable(
            {
                "channel": "x",
                "puerto": "8080",
                "obs": {"password": "secreto"},
                "clave_inventada": True,
            }
        )
        assert "clave_inventada" not in datos
        assert datos["puerto"] == 8080
        assert datos["obs"]["password"] == "secreto"

    def test_aplica_valores_por_defecto(self):
        datos = app_module._config_serializable({})
        assert datos["host"] == "127.0.0.1"
        assert datos["puerto"] == 5000
        assert datos["max_cambio"] == 100000
        assert datos["perfil_inicial"] == "Principal"
        assert datos["permitir_negativos"] is True

    def test_devuelve_copias_independientes(self):
        config = copy.deepcopy(app_module.CONFIG_POR_DEFECTO)
        datos = app_module._config_serializable(config)
        datos["overlay"]["color"] = "#000000"
        assert config["overlay"]["color"] == "#ffffff"


class TestCargarConfig:
    def test_sin_archivos_usa_los_valores_por_defecto(self):
        config = app_module.cargar_config()
        assert config["puerto"] == app_module.CONFIG_POR_DEFECTO["puerto"]
        assert config["asistente_completado"] is True
        assert config["chat_activo"] is False

    def test_usa_el_ejemplo_cuando_falta_config(self, sandbox):
        (sandbox.tmp_path / "config-ejemplo.json").write_text(
            '{"puerto": 5055, "asistente_completado": false}', encoding="utf-8"
        )
        config = app_module.cargar_config()
        assert config["puerto"] == 5055
        assert config["asistente_completado"] is False

    def test_config_json_tiene_prioridad_sobre_el_ejemplo(self, sandbox):
        (sandbox.tmp_path / "config-ejemplo.json").write_text(
            '{"puerto": 5055}', encoding="utf-8"
        )
        (sandbox.tmp_path / "config.json").write_text(
            '{"puerto": 6066}', encoding="utf-8"
        )
        assert app_module.cargar_config()["puerto"] == 6066

    def test_config_json_invalido_sigue_fallando(self, sandbox):
        (sandbox.tmp_path / "config.json").write_text("{no es json", encoding="utf-8")
        with pytest.raises(app_module.ConfigError):
            app_module.cargar_config()

    def test_ejecutable_sin_config_falla(self, monkeypatch):
        monkeypatch.setattr(app_module, "ES_CONGELADO", True)
        with pytest.raises(app_module.ConfigError):
            app_module.cargar_config()
