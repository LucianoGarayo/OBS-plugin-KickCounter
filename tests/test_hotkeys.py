# -*- coding: utf-8 -*-
"""Análisis y normalización de combinaciones de atajos."""

import pytest

import hotkeys


class TestTokens:
    def test_separa_por_mas(self):
        assert hotkeys._tokens("<ctrl>+<alt>+up") == ["<ctrl>", "<alt>", "up"]

    def test_limpia_espacios_y_mayusculas(self):
        assert hotkeys._tokens("  CTRL + ALT + Up ") == ["ctrl", "alt", "up"]

    @pytest.mark.parametrize("valor", ["", None, "   ", "++"])
    def test_vacio(self, valor):
        assert hotkeys._tokens(valor) == []


class TestNormalizar:
    def test_basico(self):
        assert hotkeys._normalizar("<ctrl>+<alt>+up") == (["ctrl", "alt"], "up")

    def test_sin_corchetes(self):
        assert hotkeys._normalizar("ctrl+alt+up") == (["ctrl", "alt"], "up")

    def test_alias_en_espanol(self):
        assert hotkeys._normalizar("CTRL + ALT + ARRIBA") == (["ctrl", "alt"], "up")

    def test_teclas_de_funcion(self):
        assert hotkeys._normalizar("ctrl+F8") == (["ctrl"], "f8")

    def test_digito(self):
        assert hotkeys._normalizar("ctrl+0") == (["ctrl"], "0")

    def test_super_tiene_alias(self):
        for alias in ("super", "win", "windows", "cmd", "meta"):
            assert hotkeys._normalizar("%s+a" % alias) == (["super"], "a")

    def test_deduplica_modificadores(self):
        assert hotkeys._normalizar("control+ctrl+shift+a") == (["ctrl", "shift"], "a")

    def test_sin_modificadores(self):
        assert hotkeys._normalizar("f5") == ([], "f5")

    @pytest.mark.parametrize("combo", ["", "   ", None])
    def test_vacia(self, combo):
        with pytest.raises(ValueError, match="vacía"):
            hotkeys._normalizar(combo)

    def test_sin_tecla_final(self):
        with pytest.raises(ValueError, match="Falta la tecla final"):
            hotkeys._normalizar("ctrl+alt")

    def test_dos_teclas_finales(self):
        with pytest.raises(ValueError, match="más de una tecla"):
            hotkeys._normalizar("ctrl+a+b")

    def test_tecla_desconocida(self):
        with pytest.raises(ValueError, match="Tecla desconocida"):
            hotkeys._normalizar("ctrl+tecla_rara")


class TestNormalizarCombo:
    def test_formato_pynput(self):
        assert hotkeys.normalizar_combo("ctrl+alt+up") == "<ctrl>+<alt>+<up>"

    def test_super_se_traduce_a_cmd(self):
        assert hotkeys.normalizar_combo("super+a") == "<cmd>+a"

    def test_tecla_unica(self):
        assert hotkeys.normalizar_combo("a") == "a"

    def test_formato_xlib(self):
        assert hotkeys.normalizar_combo("ctrl+alt+up", para_pynput=False) == (
            ["ctrl", "alt"],
            "up",
        )


class TestValidarCombinacion:
    def test_vacia_devuelve_vacia(self):
        assert hotkeys.validar_combinacion("") == ""
        assert hotkeys.validar_combinacion(None) == ""

    def test_tecla_desconocida_siempre_falla(self):
        with pytest.raises(ValueError):
            hotkeys.validar_combinacion("ctrl+inexistente")

    @pytest.mark.skipif(
        not hotkeys.backend_disponible(), reason="sin backend de atajos instalado"
    )
    def test_acepta_una_combinacion_valida(self):
        resultado = hotkeys.validar_combinacion("ctrl+alt+up")
        if hotkeys._BACKEND == "pynput":
            assert resultado == "<ctrl>+<alt>+<up>"
        else:
            assert resultado == "ctrl+alt+up"

    def test_backend_disponible_es_booleano(self):
        assert isinstance(hotkeys.backend_disponible(), bool)

    def test_mensaje_backend(self):
        mensaje = hotkeys.mensaje_backend()
        assert isinstance(mensaje, str)
        if hotkeys.backend_disponible():
            assert mensaje == ""
        else:
            assert "no disponibles" in mensaje
