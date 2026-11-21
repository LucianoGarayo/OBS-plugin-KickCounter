# -*- coding: utf-8 -*-
"""Perfiles de juego: resolución de nombres, CRUD y persistencia."""

import json

import pytest

import app as app_module


class TestResolverPerfil:
    def test_exacto(self, sandbox):
        sandbox.sembrar({"Minecraft": 1, "Elden Ring": 2}, activo="Minecraft")
        assert app_module._resolver_perfil("Minecraft") == "Minecraft"

    def test_ignora_mayusculas(self, sandbox):
        sandbox.sembrar({"Minecraft": 1}, activo="Minecraft")
        assert app_module._resolver_perfil("MINECRAFT") == "Minecraft"
        assert app_module._resolver_perfil("minecraft") == "Minecraft"

    def test_ignora_espacios_extra(self, sandbox):
        sandbox.sembrar({"Elden Ring": 1}, activo="Elden Ring")
        assert app_module._resolver_perfil("  Elden   Ring  ") == "Elden Ring"

    def test_inexistente(self, sandbox):
        sandbox.sembrar({"Minecraft": 1}, activo="Minecraft")
        assert app_module._resolver_perfil("Otro") is None

    @pytest.mark.parametrize("valor", ["", None, "   "])
    def test_vacio(self, sandbox, valor):
        sandbox.sembrar({"Minecraft": 1}, activo="Minecraft")
        assert app_module._resolver_perfil(valor) is None


class TestCrearPerfil:
    def test_crea_y_persiste(self, sandbox):
        nombre = app_module.crear_perfil("Minecraft", contador_inicial=7)

        assert nombre == "Minecraft"
        assert app_module.perfiles["Minecraft"]["contador"] == 7
        assert sandbox.leer_perfiles() == {
            "activo": "Minecraft",
            "perfiles": {"Minecraft": {"contador": 7}},
        }

    def test_el_primero_se_activa(self, sandbox):
        app_module.crear_perfil("Minecraft")
        assert app_module.perfil_actual() == "Minecraft"

    def test_activar_cambia_el_perfil_activo(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")
        app_module.crear_perfil("B", contador_inicial=5, activar=True)

        assert app_module.perfil_actual() == "B"
        assert app_module.obtener_contador() == 5
        assert sandbox.eventos("actualizar")[-1] == {"valor": 5, "perfil": "B"}

    def test_sin_activar_no_cambia_el_activo(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")
        app_module.crear_perfil("B", contador_inicial=5)

        assert app_module.perfil_actual() == "A"
        assert app_module.obtener_contador() == 1

    def test_nombre_duplicado_sin_distinguir_mayusculas(self, sandbox):
        sandbox.sembrar({"Minecraft": 1}, activo="Minecraft")
        with pytest.raises(ValueError):
            app_module.crear_perfil("MINECRAFT")

    @pytest.mark.parametrize("nombre", ["", "   ", None])
    def test_nombre_vacio(self, sandbox, nombre):
        with pytest.raises(ValueError):
            app_module.crear_perfil(nombre)

    def test_contador_inicial_invalido_queda_en_cero(self, sandbox):
        app_module.crear_perfil("X", contador_inicial="no-es-numero")
        assert app_module.perfiles["X"]["contador"] == 0


class TestCambiarPerfil:
    def test_cambia_y_persiste(self, sandbox):
        sandbox.sembrar({"A": 1, "B": 9}, activo="A")

        assert app_module.cambiar_perfil("b") is True
        assert app_module.perfil_actual() == "B"
        assert app_module.obtener_contador() == 9
        assert sandbox.leer_perfiles()["activo"] == "B"
        assert sandbox.eventos("actualizar")[-1] == {"valor": 9, "perfil": "B"}

    def test_perfil_inexistente(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")
        assert app_module.cambiar_perfil("Nope") is False
        assert app_module.perfil_actual() == "A"

    def test_mismo_perfil_no_emite(self, sandbox):
        sandbox.sembrar({"A": 3}, activo="A")

        assert app_module.cambiar_perfil("a") is True
        assert sandbox.eventos("actualizar") == []


class TestRenombrarPerfil:
    def test_renombra_conservando_el_contador(self, sandbox):
        sandbox.sembrar({"A": 5, "B": 2}, activo="B")

        assert app_module.renombrar_perfil("A", "Nuevo") == "Nuevo"
        assert set(app_module.perfiles) == {"Nuevo", "B"}
        assert app_module.perfiles["Nuevo"]["contador"] == 5
        assert "Nuevo" in sandbox.leer_perfiles()["perfiles"]

    def test_renombrar_el_activo_lo_deja_activo(self, sandbox):
        sandbox.sembrar({"A": 5, "B": 2}, activo="A")

        app_module.renombrar_perfil("A", "Nuevo")
        assert app_module.perfil_actual() == "Nuevo"
        assert sandbox.eventos("actualizar")[-1] == {"valor": 5, "perfil": "Nuevo"}

    def test_renombrar_uno_inactivo_no_cambia_el_activo(self, sandbox):
        sandbox.sembrar({"A": 5, "B": 2}, activo="B")

        app_module.renombrar_perfil("A", "Nuevo")
        assert app_module.perfil_actual() == "B"
        assert sandbox.eventos("actualizar") == []

    def test_mismo_nombre_es_idempotente(self, sandbox):
        sandbox.sembrar({"A": 5}, activo="A")
        assert app_module.renombrar_perfil("A", "A") == "A"

    def test_cambia_solo_mayusculas(self, sandbox):
        sandbox.sembrar({"A": 5}, activo="A")

        assert app_module.renombrar_perfil("A", "a") == "a"
        assert list(app_module.perfiles) == ["a"]
        assert app_module.perfil_actual() == "a"
        assert app_module.perfiles["a"]["contador"] == 5
        assert sandbox.leer_perfiles()["activo"] == "a"

    def test_inexistente(self, sandbox):
        sandbox.sembrar({"A": 5}, activo="A")
        with pytest.raises(ValueError):
            app_module.renombrar_perfil("Nope", "Otro")

    def test_nombre_nuevo_duplicado(self, sandbox):
        sandbox.sembrar({"A": 5, "B": 2}, activo="A")
        with pytest.raises(ValueError):
            app_module.renombrar_perfil("A", "b")

    def test_nombre_nuevo_vacio(self, sandbox):
        sandbox.sembrar({"A": 5}, activo="A")
        with pytest.raises(ValueError):
            app_module.renombrar_perfil("A", "   ")


class TestBorrarPerfil:
    def test_borra_uno_inactivo(self, sandbox):
        sandbox.sembrar({"A": 1, "B": 2}, activo="A")

        assert app_module.borrar_perfil("B") is True
        assert set(app_module.perfiles) == {"A"}
        assert set(sandbox.leer_perfiles()["perfiles"]) == {"A"}

    def test_no_borra_el_activo(self, sandbox):
        sandbox.sembrar({"A": 1, "B": 2}, activo="A")
        with pytest.raises(ValueError, match="perfil activo"):
            app_module.borrar_perfil("A")

    def test_no_borra_el_unico_perfil(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")
        with pytest.raises(ValueError):
            app_module.borrar_perfil("A")

    def test_inexistente(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")
        with pytest.raises(ValueError, match="No existe"):
            app_module.borrar_perfil("Nope")


class TestListados:
    def test_listar_perfiles_marca_el_activo(self, sandbox):
        sandbox.sembrar({"A": 1, "B": 2}, activo="B")
        assert app_module.listar_perfiles() == [
            {"nombre": "A", "contador": 1, "activo": False},
            {"nombre": "B", "contador": 2, "activo": True},
        ]

    def test_resumen_perfiles(self, sandbox):
        sandbox.sembrar({"B": 2}, activo="B")
        assert app_module.resumen_perfiles() == {
            "activo": "B",
            "perfiles": [{"nombre": "B", "contador": 2, "activo": True}],
        }


class TestCargarPerfiles:
    def test_migra_contador_txt_la_primera_vez(self, sandbox):
        sandbox.ruta_contador.write_text("17", encoding="utf-8")

        app_module.cargar_perfiles()

        assert app_module.perfiles == {"Principal": {"contador": 17}}
        assert app_module.perfil_actual() == "Principal"
        assert sandbox.leer_perfiles()["activo"] == "Principal"
        assert sandbox.leer_contador() == "17"

    def test_lee_el_archivo_existente(self, sandbox):
        sandbox.ruta_perfiles.write_text(
            json.dumps(
                {
                    "activo": "Elden Ring",
                    "perfiles": {
                        "Minecraft": {"contador": 12},
                        "Elden Ring": {"contador": 3},
                    },
                }
            ),
            encoding="utf-8",
        )

        app_module.cargar_perfiles()

        assert app_module.perfiles == {
            "Minecraft": {"contador": 12},
            "Elden Ring": {"contador": 3},
        }
        assert app_module.perfil_actual() == "Elden Ring"
        assert app_module.obtener_contador() == 3
        # contador.txt se mantiene como espejo del perfil activo.
        assert sandbox.leer_contador() == "3"

    def test_activo_inexistente_cae_en_el_primero(self, sandbox):
        sandbox.ruta_perfiles.write_text(
            json.dumps({"activo": "Fantasma", "perfiles": {"A": {"contador": 4}}}),
            encoding="utf-8",
        )

        app_module.cargar_perfiles()
        assert app_module.perfil_actual() == "A"
        assert app_module.obtener_contador() == 4

    def test_ignora_perfiles_duplicados(self, sandbox):
        sandbox.ruta_perfiles.write_text(
            json.dumps(
                {"perfiles": {"Minecraft": {"contador": 1}, "MINECRAFT": {"contador": 9}}}
            ),
            encoding="utf-8",
        )

        app_module.cargar_perfiles()
        assert app_module.perfiles == {"Minecraft": {"contador": 1}}

    def test_acepta_contador_plano(self, sandbox):
        sandbox.ruta_perfiles.write_text(
            json.dumps({"perfiles": {"A": 8}}), encoding="utf-8"
        )

        app_module.cargar_perfiles()
        assert app_module.perfiles == {"A": {"contador": 8}}

    def test_archivo_corrupto_se_respalda_y_se_recrea(self, sandbox):
        sandbox.ruta_perfiles.write_text("{esto no es json", encoding="utf-8")
        sandbox.ruta_contador.write_text("5", encoding="utf-8")

        app_module.cargar_perfiles()

        assert app_module.perfiles == {"Principal": {"contador": 5}}
        respaldo = sandbox.tmp_path / "perfiles.json.bak"
        assert respaldo.read_text(encoding="utf-8") == "{esto no es json"

    def test_sin_perfiles_definidos_se_recrea(self, sandbox):
        sandbox.ruta_perfiles.write_text(
            json.dumps({"perfiles": {}}), encoding="utf-8"
        )
        sandbox.ruta_contador.write_text("2", encoding="utf-8")

        app_module.cargar_perfiles()
        assert app_module.perfiles == {"Principal": {"contador": 2}}
