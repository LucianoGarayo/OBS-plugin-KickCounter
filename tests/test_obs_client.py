# -*- coding: utf-8 -*-
"""Cliente de OBS WebSocket v5: handshake, peticiones y fuente Navegador."""

import json

import pytest

import obs_client


# -------------------------------------------------
# Utilidades de prueba
# -------------------------------------------------
class WSGuionizado:
    """WebSocket falso que entrega mensajes en orden y recuerda lo enviado."""

    def __init__(self, mensajes):
        self.mensajes = list(mensajes)
        self.enviados = []
        self.cerrado = False

    def send(self, datos):
        self.enviados.append(json.loads(datos))

    def recv(self):
        if not self.mensajes:
            raise RuntimeError("el guion no tiene más mensajes")
        return json.dumps(self.mensajes.pop(0))

    def close(self):
        self.cerrado = True


class WSEco:
    """Responde a cada petición usando el requestId recién enviado."""

    def __init__(self, resultado=True, comentario="", response_data=None):
        self.resultado = resultado
        self.comentario = comentario
        self.response_data = response_data or {}
        self.enviados = []
        self.cerrado = False

    def send(self, datos):
        self.enviados.append(json.loads(datos))

    def recv(self):
        peticion = self.enviados[-1]["d"]
        return json.dumps(
            {
                "op": obs_client.OP_REQUEST_RESPONSE,
                "d": {
                    "requestType": peticion["requestType"],
                    "requestId": peticion["requestId"],
                    "requestStatus": {
                        "result": self.resultado,
                        "comment": self.comentario,
                    },
                    "responseData": self.response_data,
                },
            }
        )

    def close(self):
        self.cerrado = True


class ClienteFalso:
    """Sustituto de OBSClient que registra las peticiones recibidas."""

    def __init__(self, respuestas):
        self.respuestas = respuestas
        self.peticiones = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def peticion(self, tipo, datos=None):
        self.peticiones.append((tipo, datos))
        valor = self.respuestas.get(tipo)
        if isinstance(valor, Exception):
            raise valor
        return {} if valor is None else valor

    def tipos(self):
        return [tipo for tipo, _ in self.peticiones]


# -------------------------------------------------
# Autenticación
# -------------------------------------------------
class TestAutenticacion:
    def test_vector_conocido(self):
        # Calculado con el algoritmo del protocolo OBS WebSocket v5.
        assert (
            obs_client._autenticacion("secreto", "salt-abc", "challenge-xyz")
            == "E1qKwQsZWU7UAGDzyfT0s0pJfYn0mK3Lb9Ysr0Pwf7E="
        )

    def test_cambia_con_la_sal(self):
        a = obs_client._autenticacion("x", "sal1", "reto")
        b = obs_client._autenticacion("x", "sal2", "reto")
        assert a != b


class TestPeticion:
    def test_devuelve_response_data(self):
        cliente = obs_client.OBSClient("127.0.0.1", 4455)
        cliente.ws = WSEco(response_data={"obsVersion": "31.0"})

        assert cliente.peticion("GetVersion") == {"obsVersion": "31.0"}

    def test_envia_op_de_peticion(self):
        cliente = obs_client.OBSClient("127.0.0.1", 4455)
        cliente.ws = WSEco()
        cliente.peticion("GetVersion", {"a": 1})

        mensaje = cliente.ws.enviados[-1]
        assert mensaje["op"] == obs_client.OP_REQUEST
        assert mensaje["d"]["requestType"] == "GetVersion"
        assert mensaje["d"]["requestData"] == {"a": 1}

    def test_error_de_obs(self):
        cliente = obs_client.OBSClient("127.0.0.1", 4455)
        cliente.ws = WSEco(resultado=False, comentario="fuente inexistente")

        with pytest.raises(obs_client.OBSError, match="fuente inexistente"):
            cliente.peticion("SetInputSettings")

    def test_ignora_respuestas_ajenas(self):
        cliente = obs_client.OBSClient("127.0.0.1", 4455)
        cliente.ws = WSGuionizado(
            [
                {"op": obs_client.OP_EVENT, "d": {"evento": "algo"}},
                {
                    "op": obs_client.OP_REQUEST_RESPONSE,
                    "d": {"requestId": "otra-peticion", "responseData": {"mal": 1}},
                },
                {
                    "op": obs_client.OP_REQUEST_RESPONSE,
                    "d": {
                        "requestId": "no-coincide",
                        "requestStatus": {"result": True},
                    },
                },
            ]
        )
        # El requestId real nunca aparece: la conexión se agota y falla.
        with pytest.raises(obs_client.OBSError, match="perdió la conexión"):
            cliente.peticion("GetVersion")
        assert cliente.ws is None

    def test_conexion_cerrada(self):
        cliente = obs_client.OBSClient("127.0.0.1", 4455)
        with pytest.raises(obs_client.OBSError, match="cerrada"):
            cliente.peticion("GetVersion")


class TestConectar:
    def _instalar(self, monkeypatch, ws):
        monkeypatch.setattr(
            obs_client.websocket, "create_connection", lambda *a, **k: ws
        )

    def test_sin_autenticacion(self, monkeypatch):
        ws = WSGuionizado(
            [
                {"op": obs_client.OP_HELLO, "d": {"obsWebSocketVersion": "5.5"}},
                {"op": obs_client.OP_IDENTIFIED, "d": {}},
            ]
        )
        self._instalar(monkeypatch, ws)

        cliente = obs_client.OBSClient("127.0.0.1", 4455)
        assert cliente.conectar() == "5.5"
        assert ws.enviados[-1]["op"] == obs_client.OP_IDENTIFY
        assert "authentication" not in ws.enviados[-1]["d"]

    def test_exige_password_si_obs_lo_pide(self, monkeypatch):
        ws = WSGuionizado(
            [
                {
                    "op": obs_client.OP_HELLO,
                    "d": {"authentication": {"salt": "s", "challenge": "c"}},
                }
            ]
        )
        self._instalar(monkeypatch, ws)

        cliente = obs_client.OBSClient("127.0.0.1", 4455, password="")
        with pytest.raises(obs_client.OBSError, match="contraseña"):
            cliente.conectar()

    def test_envia_la_autenticacion(self, monkeypatch):
        ws = WSGuionizado(
            [
                {
                    "op": obs_client.OP_HELLO,
                    "d": {
                        "obsWebSocketVersion": "5.5",
                        "authentication": {"salt": "salt-abc", "challenge": "challenge-xyz"},
                    },
                },
                {"op": obs_client.OP_IDENTIFIED, "d": {}},
            ]
        )
        self._instalar(monkeypatch, ws)

        cliente = obs_client.OBSClient("127.0.0.1", 4455, password="secreto")
        cliente.conectar()

        assert ws.enviados[-1]["d"]["authentication"] == (
            "E1qKwQsZWU7UAGDzyfT0s0pJfYn0mK3Lb9Ysr0Pwf7E="
        )

    def test_saludo_inesperado(self, monkeypatch):
        ws = WSGuionizado([{"op": obs_client.OP_EVENT, "d": {}}])
        self._instalar(monkeypatch, ws)

        with pytest.raises(obs_client.OBSError, match="inesperada"):
            obs_client.OBSClient("127.0.0.1", 4455).conectar()

    def test_no_puede_conectar(self, monkeypatch):
        def falla(*_a, **_k):
            raise OSError("conexión rechazada")

        monkeypatch.setattr(obs_client.websocket, "create_connection", falla)

        with pytest.raises(obs_client.OBSError, match="No se pudo conectar"):
            obs_client.OBSClient("127.0.0.1", 4455).conectar()


class TestClienteDesdeConfig:
    def test_usa_valores_por_defecto(self):
        cliente = obs_client._cliente({})
        assert cliente.url == "ws://127.0.0.1:4455"
        assert cliente.password == ""

    def test_toma_los_valores_configurados(self):
        cliente = obs_client._cliente(
            {"host": "192.168.0.5", "puerto": "4460", "password": "clave"}
        )
        assert cliente.url == "ws://192.168.0.5:4460"
        assert cliente.password == "clave"


# -------------------------------------------------
# Fuente Navegador
# -------------------------------------------------
class TestAplicar:
    def _instalar(self, monkeypatch, respuestas):
        cliente = ClienteFalso(respuestas)
        monkeypatch.setattr(obs_client, "_cliente", lambda config: cliente)
        return cliente

    BASE = {
        "GetVersion": {"obsVersion": "31.0", "obsWebSocketVersion": "5.5"},
        "GetCurrentProgramScene": {"currentProgramSceneName": "Escena"},
        "GetInputList": {"inputs": []},
        "CreateInput": {},
        "GetSceneItemId": {"sceneItemId": 7},
        "GetVideoSettings": {"baseWidth": 1920, "baseHeight": 1080},
    }

    def test_crea_la_fuente_si_no_existe(self, monkeypatch):
        cliente = self._instalar(monkeypatch, dict(self.BASE))

        resultado = obs_client.aplicar({}, "http://127.0.0.1:5000/overlay")

        assert "CreateInput" in cliente.tipos()
        datos = dict(cliente.peticiones)["CreateInput"]
        assert datos["inputKind"] == "browser_source"
        assert datos["inputName"] == "Contador Kick"
        assert datos["sceneName"] == "Escena"
        assert datos["inputSettings"]["url"] == "http://127.0.0.1:5000/overlay"
        assert resultado["escena"] == "Escena"
        assert resultado["url"] == "http://127.0.0.1:5000/overlay"

    def test_actualiza_la_fuente_si_existe(self, monkeypatch):
        respuestas = dict(self.BASE)
        respuestas["GetInputList"] = {"inputs": [{"inputName": "Contador Kick"}]}
        cliente = self._instalar(monkeypatch, respuestas)

        obs_client.aplicar({}, "http://127.0.0.1:5000/overlay")

        assert "SetInputSettings" in cliente.tipos()
        assert "CreateInput" not in cliente.tipos()
        datos = dict(cliente.peticiones)["SetInputSettings"]
        assert datos["inputSettings"]["url"] == "http://127.0.0.1:5000/overlay"

    def test_usa_la_escena_configurada(self, monkeypatch):
        cliente = self._instalar(monkeypatch, dict(self.BASE))

        resultado = obs_client.aplicar({"escena": "Manual"}, "u")

        assert "GetCurrentProgramScene" not in cliente.tipos()
        assert resultado["escena"] == "Manual"

    def test_error_si_no_hay_escena(self, monkeypatch):
        respuestas = dict(self.BASE)
        respuestas["GetCurrentProgramScene"] = {}
        self._instalar(monkeypatch, respuestas)

        with pytest.raises(obs_client.OBSError, match="escena"):
            obs_client.aplicar({}, "u")

    def test_crea_el_elemento_de_escena_si_falta(self, monkeypatch):
        respuestas = dict(self.BASE)
        respuestas["GetSceneItemId"] = obs_client.OBSError("no está en la escena")
        respuestas["CreateSceneItem"] = {"sceneItemId": 12}
        cliente = self._instalar(monkeypatch, respuestas)

        obs_client.aplicar({}, "u")

        assert "CreateSceneItem" in cliente.tipos()
        transform = dict(cliente.peticiones)["SetSceneItemTransform"]
        assert transform["sceneItemId"] == 12

    def test_ajusta_el_tamano_a_la_salida_de_video(self, monkeypatch):
        respuestas = dict(self.BASE)
        respuestas["GetVideoSettings"] = {"baseWidth": 2560, "baseHeight": 1440}
        cliente = self._instalar(monkeypatch, respuestas)

        obs_client.aplicar({"ancho": 800, "alto": 600}, "u")

        datos = dict(cliente.peticiones)["SetSceneItemTransform"]
        assert datos["sceneItemTransform"]["boundsWidth"] == 2560.0
        assert datos["sceneItemTransform"]["boundsHeight"] == 1440.0

    def test_respeta_ancho_y_alto_configurados(self, monkeypatch):
        cliente = self._instalar(monkeypatch, dict(self.BASE))

        obs_client.aplicar({"ancho": 800, "alto": 600}, "u")

        datos = dict(cliente.peticiones)["CreateInput"]
        assert datos["inputSettings"]["width"] == 800
        assert datos["inputSettings"]["height"] == 600

    def test_nombre_de_fuente_personalizado(self, monkeypatch):
        respuestas = dict(self.BASE)
        respuestas["GetInputList"] = {"inputs": [{"inputName": "Otra"}]}
        cliente = self._instalar(monkeypatch, respuestas)

        resultado = obs_client.aplicar({"fuente": "Mi contador"}, "u")

        assert resultado["fuente"] == "Mi contador"
        assert "CreateInput" in cliente.tipos()
