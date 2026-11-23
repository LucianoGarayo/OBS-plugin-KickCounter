# -*- coding: utf-8 -*-
"""Fixtures compartidas por la suite de Contador Kick.

Todas las pruebas corren contra un directorio temporal y contra el estado
global de `app.py` reiniciado, de modo que nunca se tocan los archivos reales
del programa (`config.json`, `perfiles.json`, `contador.txt`, `copias/`).
"""

import copy
import json
import os
import sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import app as app_module


class Sandbox:
    """Acceso al estado aislado y a lo que la aplicación emitió."""

    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.emitidos = []
        self.llamadas = {"hotkeys": 0, "obs": 0, "chat": 0}

    # --- rutas aisladas -------------------------------------------------
    @property
    def ruta_config(self):
        return self.tmp_path / "config.json"

    @property
    def ruta_perfiles(self):
        return self.tmp_path / "perfiles.json"

    @property
    def ruta_contador(self):
        return self.tmp_path / "contador.txt"

    @property
    def ruta_copias(self):
        return self.tmp_path / "copias"

    # --- utilidades -----------------------------------------------------
    def eventos(self, nombre):
        return [datos for evento, datos in self.emitidos if evento == nombre]

    def sembrar(self, perfiles, activo=None):
        """Carga perfiles en memoria sin pasar por el disco."""
        app_module.perfiles.clear()
        app_module.perfiles.update(
            {nombre: {"contador": valor} for nombre, valor in perfiles.items()}
        )
        if activo is None:
            activo = next(iter(perfiles))
        app_module.perfil_activo = activo
        app_module.contador = app_module.perfiles[activo]["contador"]

    def leer_perfiles(self):
        with open(self.ruta_perfiles, "r", encoding="utf-8") as archivo:
            return json.load(archivo)

    def leer_contador(self):
        with open(self.ruta_contador, "r", encoding="utf-8") as archivo:
            return archivo.read()

    def leer_config(self):
        with open(self.ruta_config, "r", encoding="utf-8") as archivo:
            return json.load(archivo)


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """Aísla rutas, estado global, emisiones y efectos secundarios."""
    monkeypatch.setattr(app_module, "directorio_base", str(tmp_path))
    monkeypatch.setattr(app_module, "ruta_config", str(tmp_path / "config.json"))
    monkeypatch.setattr(
        app_module, "ruta_config_incluida", str(tmp_path / "config-incluida.json")
    )
    monkeypatch.setattr(
        app_module, "ruta_config_ejemplo", str(tmp_path / "config-ejemplo.json")
    )
    monkeypatch.setattr(app_module, "ruta_contador", str(tmp_path / "contador.txt"))
    monkeypatch.setattr(app_module, "ruta_perfiles", str(tmp_path / "perfiles.json"))
    monkeypatch.setattr(app_module, "ruta_log", str(tmp_path / "contador.log"))
    monkeypatch.setattr(app_module, "ruta_copias", str(tmp_path / "copias"))

    monkeypatch.setattr(app_module, "HOST", "127.0.0.1")
    monkeypatch.setattr(app_module, "PUERTO", 5000)
    monkeypatch.setattr(app_module, "URL_LOCAL", "http://127.0.0.1:5000")

    monkeypatch.setattr(
        app_module, "CONFIG", copy.deepcopy(app_module.CONFIG_POR_DEFECTO)
    )
    monkeypatch.setattr(app_module, "contador", 0)
    monkeypatch.setattr(app_module, "perfiles", {})
    monkeypatch.setattr(app_module, "perfil_activo", "")
    monkeypatch.setattr(
        app_module,
        "estado_hotkeys",
        {"activo": False, "mensaje": "Desactivados", "combinaciones": {}},
    )
    monkeypatch.setattr(app_module, "gestor_hotkeys", None)
    monkeypatch.setattr(app_module, "gestor_obs", None)
    monkeypatch.setattr(app_module, "icono_global", None)
    monkeypatch.setattr(app_module, "ventana_escritorio", None)

    caja = Sandbox(tmp_path)

    monkeypatch.setattr(
        app_module.socketio,
        "emit",
        lambda evento, datos=None: caja.emitidos.append(
            (evento, copy.deepcopy(datos))
        ),
    )

    # Los subsistemas con hilos reales (atajos, OBS, chat) se contabilizan
    # en lugar de arrancarse.
    monkeypatch.setattr(
        app_module,
        "configurar_hotkeys",
        lambda: caja.llamadas.__setitem__("hotkeys", caja.llamadas["hotkeys"] + 1),
    )
    monkeypatch.setattr(
        app_module,
        "configurar_obs",
        lambda: caja.llamadas.__setitem__("obs", caja.llamadas["obs"] + 1),
    )
    monkeypatch.setattr(
        app_module,
        "reiniciar_chat",
        lambda: caja.llamadas.__setitem__("chat", caja.llamadas["chat"] + 1),
    )

    return caja


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    """Impide que la suite salga a Internet al resolver un canal de Kick."""
    peticiones = []

    def resolver_falso(canal):
        peticiones.append(canal)
        raise app_module.ConfigError(
            "resolución de canal deshabilitada durante las pruebas"
        )

    monkeypatch.setattr(app_module, "resolver_chatroom_id", resolver_falso)
    return peticiones


@pytest.fixture
def resolver_canal(monkeypatch):
    """Permite que una prueba simule un canal resuelto por Kick."""

    def instalar(chatroom_id=123456):
        monkeypatch.setattr(
            app_module, "resolver_chatroom_id", lambda canal: chatroom_id
        )
        return chatroom_id

    return instalar


@pytest.fixture
def cliente_api():
    """Cliente HTTP de Flask contra la aplicación real."""
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as cliente:
        yield cliente
