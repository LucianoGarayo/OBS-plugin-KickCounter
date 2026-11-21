# -*- coding: utf-8 -*-
"""Copias de seguridad, exportación, importación y restauración."""

import json
import re

import pytest

import app as app_module


def escribir_copia(sandbox, nombre, contenido):
    sandbox.ruta_copias.mkdir(parents=True, exist_ok=True)
    (sandbox.ruta_copias / nombre).write_text(
        json.dumps(contenido), encoding="utf-8"
    )


class TestExtraerPerfiles:
    def test_formato_actual(self):
        cargados, activo = app_module._extraer_perfiles(
            {"activo": "B", "perfiles": {"A": {"contador": 1}, "B": {"contador": 2}}}
        )
        assert cargados == {"A": {"contador": 1}, "B": {"contador": 2}}
        assert activo == "B"

    def test_respaldo_completo_anidado(self):
        cargados, activo = app_module._extraer_perfiles(
            {
                "perfiles": {
                    "activo": "A",
                    "perfiles": {"A": {"contador": 3}},
                }
            }
        )
        assert cargados == {"A": {"contador": 3}}
        assert activo == "A"

    def test_formato_antiguo_plano(self):
        cargados, activo = app_module._extraer_perfiles(
            {"A": {"contador": 1}, "B": 5}
        )
        assert cargados == {"A": {"contador": 1}, "B": {"contador": 5}}
        assert activo == "A"

    def test_activo_inexistente_cae_en_el_primero(self):
        cargados, activo = app_module._extraer_perfiles(
            {"activo": "Fantasma", "perfiles": {"A": {"contador": 1}}}
        )
        assert activo == "A"
        assert cargados == {"A": {"contador": 1}}

    def test_ignora_duplicados_sin_distinguir_mayusculas(self):
        cargados, _ = app_module._extraer_perfiles(
            {"perfiles": {"A": 1, "a": 2}}
        )
        assert cargados == {"A": {"contador": 1}}

    def test_normaliza_nombres(self):
        cargados, activo = app_module._extraer_perfiles(
            {"perfiles": {"  Elden   Ring  ": 3}}
        )
        assert cargados == {"Elden Ring": {"contador": 3}}
        assert activo == "Elden Ring"

    @pytest.mark.parametrize("datos", [None, [], "texto", {}])
    def test_entradas_invalidas(self, datos):
        with pytest.raises(ValueError):
            app_module._extraer_perfiles(datos)


class TestCrearRespaldo:
    def test_crea_un_archivo_valido(self, sandbox):
        sandbox.sembrar({"A": 4}, activo="A")

        nombre = app_module.crear_respaldo("prueba")

        assert re.fullmatch(r"respaldo-\d{8}-\d{6}-\d{6}\.json", nombre)
        datos = json.loads((sandbox.ruta_copias / nombre).read_text(encoding="utf-8"))
        assert datos["version"] == 2
        assert datos["motivo"] == "prueba"
        assert datos["perfiles"]["activo"] == "A"
        assert datos["perfiles"]["perfiles"]["A"]["contador"] == 4
        assert "config" in datos and "fecha" in datos

    def test_crea_la_carpeta_si_no_existe(self, sandbox):
        assert not sandbox.ruta_copias.exists()
        assert app_module.crear_respaldo() is not None
        assert sandbox.ruta_copias.is_dir()

    def test_devuelve_none_si_no_puede_escribir(self, sandbox, monkeypatch):
        monkeypatch.setattr(
            app_module.os,
            "replace",
            lambda *_a, **_k: (_ for _ in ()).throw(OSError("sin disco")),
        )
        assert app_module.crear_respaldo() is None

    def test_no_deja_temporales(self, sandbox):
        nombre = app_module.crear_respaldo()
        temporales = list(sandbox.ruta_copias.glob("*.tmp"))
        assert temporales == []
        assert (sandbox.ruta_copias / nombre).exists()


class TestLimitarCopias:
    def test_conserva_las_mas_nuevas(self, sandbox):
        app_module.CONFIG["copias"]["maximo"] = 2
        sandbox.ruta_copias.mkdir(parents=True, exist_ok=True)
        nombres = ["respaldo-20260101-00000%d-000000.json" % i for i in range(5)]
        for nombre in nombres:
            (sandbox.ruta_copias / nombre).write_text("{}", encoding="utf-8")

        app_module._limitar_copias()

        restantes = sorted(p.name for p in sandbox.ruta_copias.iterdir())
        assert restantes == nombres[-2:]

    def test_no_hace_nada_si_hay_pocas(self, sandbox):
        app_module.CONFIG["copias"]["maximo"] = 10
        sandbox.ruta_copias.mkdir(parents=True, exist_ok=True)
        (sandbox.ruta_copias / "respaldo-a.json").write_text("{}", encoding="utf-8")

        app_module._limitar_copias()
        assert len(list(sandbox.ruta_copias.iterdir())) == 1

    def test_ignora_archivos_que_no_son_json(self, sandbox):
        app_module.CONFIG["copias"]["maximo"] = 1
        escribir_copia(sandbox, "respaldo-1.json", {"perfiles": {"A": 1}})
        escribir_copia(sandbox, "respaldo-2.json", {"perfiles": {"A": 1}})
        (sandbox.ruta_copias / "nota.txt").write_text("x", encoding="utf-8")

        app_module._limitar_copias()

        assert (sandbox.ruta_copias / "nota.txt").exists()
        assert len(list(sandbox.ruta_copias.glob("*.json"))) == 1


class TestListarCopias:
    def test_mas_reciente_primero(self, sandbox):
        escribir_copia(
            sandbox, "respaldo-1.json",
            {"fecha": "2026-01-01T10:00:00", "motivo": "inicio",
             "perfiles": {"activo": "A", "perfiles": {"A": {"contador": 1}}}},
        )
        escribir_copia(
            sandbox, "respaldo-2.json",
            {"fecha": "2026-01-02T10:00:00", "motivo": "manual",
             "perfiles": {"activo": "A", "perfiles": {"A": {"contador": 1},
                                                      "B": {"contador": 2}}}},
        )

        copias = app_module.listar_copias()

        assert [c["nombre"] for c in copias] == ["respaldo-2.json", "respaldo-1.json"]
        assert copias[0]["perfiles"] == 2
        assert copias[0]["motivo"] == "manual"

    def test_carpeta_inexistente(self, sandbox):
        assert app_module.listar_copias() == []

    def test_copia_ilegible_se_informa(self, sandbox):
        sandbox.ruta_copias.mkdir(parents=True, exist_ok=True)
        (sandbox.ruta_copias / "rota.json").write_text("{no json", encoding="utf-8")

        copias = app_module.listar_copias()

        assert copias[0]["nombre"] == "rota.json"
        assert copias[0]["motivo"] == "No se pudo leer"


class TestRutaCopia:
    def test_acepta_una_copia_existente(self, sandbox):
        escribir_copia(sandbox, "ok.json", {"perfiles": {}})
        ruta = app_module._ruta_copia("ok.json")
        assert ruta == str(sandbox.ruta_copias / "ok.json")

    def test_rechaza_inexistente(self, sandbox):
        with pytest.raises(ValueError, match="No existe"):
            app_module._ruta_copia("nada.json")

    @pytest.mark.parametrize("nombre", ["", None, "copia.txt"])
    def test_rechaza_nombres_invalidos(self, sandbox, nombre):
        with pytest.raises(ValueError):
            app_module._ruta_copia(nombre)

    def test_no_permite_salir_de_la_carpeta(self, sandbox):
        # Un archivo fuera de copias/ no debe alcanzarse con ../
        sandbox.tmp_path.joinpath("fuera.json").write_text("{}", encoding="utf-8")

        with pytest.raises(ValueError, match="No existe"):
            app_module._ruta_copia("../fuera.json")


class TestImportarRespaldo:
    def test_importa_perfiles(self, sandbox):
        sandbox.sembrar({"Viejo": 1}, activo="Viejo")

        resultado = app_module.importar_respaldo(
            {
                "perfiles": {
                    "activo": "Nuevo",
                    "perfiles": {"Nuevo": {"contador": 9}},
                }
            }
        )

        assert resultado["perfiles"] == 1
        assert resultado["activo"] == "Nuevo"
        assert resultado["configuracion"] is False
        assert app_module.perfil_actual() == "Nuevo"
        assert app_module.obtener_contador() == 9
        assert sandbox.leer_perfiles()["perfiles"]["Nuevo"]["contador"] == 9

    def test_crea_copia_previa(self, sandbox):
        sandbox.sembrar({"A": 1}, activo="A")

        app_module.importar_respaldo({"perfiles": {"A": 2}})

        copias = app_module.listar_copias()
        assert len(copias) == 1
        assert copias[0]["motivo"] == "antes de importar"

    def test_importa_configuracion(self, sandbox):
        resultado = app_module.importar_respaldo(
            {
                "perfiles": {"A": 1},
                "config": {
                    "chatroom_id": 77,
                    "usuarios_permitidos": ["Nuevo"],
                    "overlay": {"color": "#123456"},
                },
            }
        )

        assert resultado["configuracion"] is True
        assert app_module.CONFIG["chatroom_id"] == 77
        assert app_module.CONFIG["usuarios_permitidos"] == ["nuevo"]
        assert app_module.CONFIG["overlay"]["color"] == "#123456"
        assert sandbox.leer_config()["chatroom_id"] == 77

    def test_config_invalida_aborta_sin_tocar_el_estado(self, sandbox):
        sandbox.sembrar({"Original": 5}, activo="Original")

        with pytest.raises(app_module.ConfigError):
            app_module.importar_respaldo(
                {"perfiles": {"A": 1}, "config": {"usuarios_permitidos": "no-es-lista"}}
            )

        assert app_module.perfil_actual() == "Original"
        assert app_module.obtener_contador() == 5

    @pytest.mark.parametrize("datos", [None, [], {"perfiles": {}}])
    def test_rechaza_respaldos_invalidos(self, sandbox, datos):
        with pytest.raises(ValueError):
            app_module.importar_respaldo(datos)


class TestRestaurarCopia:
    def test_restaura_el_estado_guardado(self, sandbox):
        sandbox.sembrar({"A": 3}, activo="A")
        nombre = app_module.crear_respaldo("inicio")

        sandbox.sembrar({"B": 100}, activo="B")
        resultado = app_module.restaurar_copia(nombre)

        assert resultado["nombre"] == nombre
        assert app_module.perfil_actual() == "A"
        assert app_module.obtener_contador() == 3
        assert "B" not in app_module.perfiles

    def test_nombre_inexistente(self, sandbox):
        with pytest.raises(ValueError, match="No existe"):
            app_module.restaurar_copia("no-existe.json")


class TestDatosRespaldo:
    def test_incluye_config_y_perfiles(self, sandbox):
        sandbox.sembrar({"A": 2}, activo="A")

        datos = app_module.datos_respaldo("manual")

        assert datos["version"] == 2
        assert datos["motivo"] == "manual"
        assert datos["config"]["host"] == "127.0.0.1"
        assert datos["perfiles"] == {
            "activo": "A",
            "perfiles": {"A": {"contador": 2}},
        }
        assert "fecha" in datos
