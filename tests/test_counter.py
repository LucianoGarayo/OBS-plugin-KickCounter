# -*- coding: utf-8 -*-
"""Actualización del contador y persistencia en disco."""

import pytest

import app as app_module


class TestAplicarCambio:
    def test_suma_sobre_el_perfil_activo(self, sandbox):
        sandbox.sembrar({"A": 10}, activo="A")

        assert app_module.aplicar_cambio(delta=5) == 15
        assert app_module.obtener_contador() == 15
        assert app_module.perfiles["A"]["contador"] == 15

    def test_resta(self, sandbox):
        sandbox.sembrar({"A": 10}, activo="A")
        assert app_module.aplicar_cambio(delta=-4) == 6

    def test_valor_exacto(self, sandbox):
        sandbox.sembrar({"A": 10}, activo="A")
        assert app_module.aplicar_cambio(valor=42) == 42

    def test_persiste_en_ambos_archivos(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")

        app_module.aplicar_cambio(delta=3)

        assert sandbox.leer_perfiles()["perfiles"]["A"]["contador"] == 4
        assert sandbox.leer_contador() == "4"

    def test_emite_el_nuevo_valor(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")

        app_module.aplicar_cambio(delta=2)

        assert sandbox.eventos("actualizar")[-1] == {"valor": 3, "perfil": "A"}

    def test_permite_negativos_por_defecto(self, sandbox):
        sandbox.sembrar({"A": 2}, activo="A")
        assert app_module.aplicar_cambio(delta=-10) == -8

    def test_no_permite_negativos_cuando_se_desactiva(self, sandbox):
        app_module.CONFIG["permitir_negativos"] = False
        sandbox.sembrar({"A": 2}, activo="A")

        assert app_module.aplicar_cambio(delta=-10) == 0

    def test_no_afecta_otros_perfiles(self, sandbox):
        sandbox.sembrar({"A": 1, "B": 100}, activo="A")

        app_module.aplicar_cambio(delta=9)

        assert app_module.perfiles["A"]["contador"] == 10
        assert app_module.perfiles["B"]["contador"] == 100

    def test_el_contador_sigue_cambiando_sin_perfil_activo(self, sandbox):
        # Estado transitorio: todavía no se cargó ningún perfil.
        assert app_module.aplicar_cambio(delta=4) == 4
        assert app_module.obtener_contador() == 4


class TestArchivoContador:
    def test_guarda_y_carga(self, sandbox):
        app_module.guardar_contador(-7)
        assert app_module.cargar_contador() == -7

    def test_archivo_inexistente_devuelve_cero(self, sandbox):
        assert app_module.cargar_contador() == 0

    def test_contenido_invalido_devuelve_cero(self, sandbox):
        sandbox.ruta_contador.write_text("no-es-un-numero", encoding="utf-8")
        assert app_module.cargar_contador() == 0

    def test_escritura_atomica_sin_temporales(self, sandbox):
        app_module.guardar_contador(3)
        app_module.guardar_contador(4)

        assert sandbox.leer_contador() == "4"
        assert not (sandbox.tmp_path / "contador.txt.tmp").exists()

    @pytest.mark.parametrize("valor", [0, 1, -1, 999999])
    def test_ida_y_vuelta(self, sandbox, valor):
        app_module.guardar_contador(valor)
        assert app_module.cargar_contador() == valor
