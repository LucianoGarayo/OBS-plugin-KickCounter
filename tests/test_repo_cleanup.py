# -*- coding: utf-8 -*-
"""Pruebas de regresión del paquete de configuración versionado."""

import json
import os

import app as app_module

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_config_example_sanitizado_carga_con_valores_base():
    """El modelo versionado no lleva canal, usuarios ni credenciales."""
    with open(
        os.path.join(RAIZ, "config.example.json"), "r", encoding="utf-8"
    ) as archivo:
        datos = json.load(archivo)

    assert datos["api_token"] == ""
    assert datos["obs"]["password"] == ""
    assert datos["channel"] == ""
    assert datos["usuarios_permitidos"] == []

    config, _ = app_module._normalizar_config_datos(datos)
    assert config["puerto"] == 5000
    assert config["asistente_completado"] is False


def test_config_incluida_tiene_prioridad_sobre_el_ejemplo(sandbox):
    """El config.json empaquetado gana sobre config.example.json."""
    (sandbox.tmp_path / "config-ejemplo.json").write_text(
        '{"puerto": 5055}', encoding="utf-8"
    )
    (sandbox.tmp_path / "config-incluida.json").write_text(
        '{"puerto": 7077}', encoding="utf-8"
    )

    assert app_module.cargar_config()["puerto"] == 7077
