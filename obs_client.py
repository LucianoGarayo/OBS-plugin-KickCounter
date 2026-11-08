# -*- coding: utf-8 -*-
"""Cliente mínimo para OBS WebSocket v5.

Permite crear o actualizar una fuente de tipo Navegador con el overlay del
contador. No requiere el plugin ``obsws-python``: usa ``websocket-client``,
que ya es una dependencia del proyecto.
"""

import base64
import hashlib
import json
import logging
import threading
import uuid

import websocket

log = logging.getLogger(__name__)

OP_HELLO = 0
OP_IDENTIFY = 1
OP_IDENTIFIED = 2
OP_EVENT = 5
OP_REQUEST = 6
OP_REQUEST_RESPONSE = 7


class OBSError(Exception):
    pass


def _autenticacion(password, salt, challenge):
    """Calcula la cadena de autenticación de OBS WebSocket v5."""
    secreto = base64.b64encode(
        hashlib.sha256((password + salt).encode("utf-8")).digest()
    )
    return base64.b64encode(
        hashlib.sha256(secreto + challenge.encode("utf-8")).digest()
    ).decode("ascii")


class OBSClient:
    def __init__(self, host, puerto, password="", timeout=8):
        self.url = "ws://%s:%s" % (host, puerto)
        self.password = password or ""
        self.timeout = timeout
        self.ws = None
        self._contador = 0

    def conectar(self):
        self.cerrar()
        try:
            self.ws = websocket.create_connection(
                self.url,
                timeout=self.timeout,
                http_proxy_host=None,
                http_proxy_port=None,
            )
        except Exception as error:
            raise OBSError(
                "No se pudo conectar a OBS en %s: %s" % (self.url, error)
            ) from error

        try:
            hello = json.loads(self.ws.recv())
        except Exception as error:
            self.cerrar()
            raise OBSError("OBS no respondió al saludo: %s" % error) from error

        if hello.get("op") != OP_HELLO:
            self.cerrar()
            raise OBSError("Respuesta inesperada de OBS al conectar.")

        datos = hello.get("d") or {}
        version = datos.get("obsWebSocketVersion", "?")
        identificacion = {"rpcVersion": 1}
        autenticacion = datos.get("authentication")

        if autenticacion:
            if not self.password:
                self.cerrar()
                raise OBSError(
                    "OBS pide contraseña. Configurá la contraseña de "
                    "OBS WebSocket."
                )
            identificacion["authentication"] = _autenticacion(
                self.password,
                autenticacion.get("salt", ""),
                autenticacion.get("challenge", ""),
            )

        self._enviar({"op": OP_IDENTIFY, "d": identificacion})

        try:
            while True:
                mensaje = json.loads(self.ws.recv())
                op = mensaje.get("op")
                if op == OP_IDENTIFIED:
                    return version
                if op == OP_HELLO:
                    raise OBSError(
                        "OBS volvió a pedir identificación. "
                        "Verificá la contraseña."
                    )
                if op == OP_REQUEST_RESPONSE:
                    datos_respuesta = mensaje.get("d") or {}
                    estado = datos_respuesta.get("requestStatus") or {}
                    if not estado.get("result", True):
                        raise OBSError(
                            "OBS rechazó la identificación: %s"
                            % (estado.get("comment") or estado.get("code"))
                        )
                    # Algunos servidores responden a Identify como petición.
                    return version
        except OBSError:
            self.cerrar()
            raise
        except Exception as error:
            self.cerrar()
            raise OBSError("No se pudo autenticar con OBS: %s" % error) from error

    def _enviar(self, mensaje):
        if self.ws is None:
            raise OBSError("La conexión con OBS está cerrada.")
        self.ws.send(json.dumps(mensaje))

    def peticion(self, tipo, datos=None):
        if self.ws is None:
            raise OBSError("La conexión con OBS está cerrada.")

        self._contador += 1
        request_id = "contador-kick-%s" % uuid.uuid4().hex[:10]
        self._enviar(
            {
                "op": OP_REQUEST,
                "d": {
                    "requestType": tipo,
                    "requestId": request_id,
                    "requestData": datos or {},
                },
            }
        )

        while True:
            try:
                mensaje = json.loads(self.ws.recv())
            except Exception as error:
                self.cerrar()
                raise OBSError("Se perdió la conexión con OBS: %s" % error) from error

            if mensaje.get("op") != OP_REQUEST_RESPONSE:
                continue

            respuesta = mensaje.get("d") or {}
            if respuesta.get("requestId") != request_id:
                continue

            estado = respuesta.get("requestStatus") or {}
            if not estado.get("result"):
                raise OBSError(
                    "%s: %s"
                    % (tipo, estado.get("comment") or estado.get("code"))
                )
            return respuesta.get("responseData") or {}

    def cerrar(self):
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
            self.ws = None

    def __enter__(self):
        self.conectar()
        return self

    def __exit__(self, *_):
        self.cerrar()


def _cliente(config):
    return OBSClient(
        str(config.get("host") or "127.0.0.1").strip(),
        int(config.get("puerto") or 4455),
        str(config.get("password") or ""),
    )


def probar(config):
    """Prueba la conexión y devuelve información de OBS."""
    with _cliente(config) as cliente:
        version = cliente.peticion("GetVersion")
        escena = cliente.peticion("GetCurrentProgramScene")
        escenas = cliente.peticion("GetSceneList")
        return {
            "version": version.get("obsVersion")
            or version.get("obsWebSocketVersion")
            or "?",
            "websocket": version.get("obsWebSocketVersion", "?"),
            "escena_actual": escena.get("currentProgramSceneName")
            or escena.get("sceneName")
            or "",
            "escenas": [
                escena.get("sceneName")
                for escena in (escenas.get("scenes") or [])
                if escena.get("sceneName")
            ],
        }


def aplicar(config, url_overlay):
    """Crea o actualiza la fuente Navegador en OBS.

    Si ``escena`` está vacía, se usa la escena que está al aire.
    """
    fuente = str(config.get("fuente") or "Contador Kick").strip() or "Contador Kick"
    ancho = int(config.get("ancho") or 1920)
    alto = int(config.get("alto") or 1080)
    escena_configurada = str(config.get("escena") or "").strip()

    with _cliente(config) as cliente:
        version = cliente.peticion("GetVersion")
        if escena_configurada:
            escena = escena_configurada
        else:
            actual = cliente.peticion("GetCurrentProgramScene")
            escena = (
                actual.get("currentProgramSceneName")
                or actual.get("sceneName")
                or ""
            )
        if not escena:
            raise OBSError("No se pudo determinar la escena de OBS.")

        entradas = cliente.peticion("GetInputList").get("inputs") or []
        existe = any(entrada.get("inputName") == fuente for entrada in entradas)

        ajustes = {
            "url": url_overlay,
            "width": ancho,
            "height": alto,
            "shutdown": False,
            "restart_when_active": True,
        }

        if existe:
            cliente.peticion(
                "SetInputSettings",
                {
                    "inputName": fuente,
                    "inputSettings": ajustes,
                    "overlay": True,
                },
            )
        else:
            cliente.peticion(
                "CreateInput",
                {
                    "sceneName": escena,
                    "inputName": fuente,
                    "inputKind": "browser_source",
                    "inputSettings": ajustes,
                    "sceneItemEnabled": True,
                },
            )

        try:
            item_id = cliente.peticion(
                "GetSceneItemId",
                {"sceneName": escena, "sourceName": fuente},
            ).get("sceneItemId")
        except OBSError:
            item_id = cliente.peticion(
                "CreateSceneItem",
                {
                    "sceneName": escena,
                    "sourceName": fuente,
                    "sceneItemEnabled": True,
                },
            ).get("sceneItemId")

        if item_id is not None:
            video = cliente.peticion("GetVideoSettings")
            base_ancho = int(video.get("baseWidth") or ancho)
            base_alto = int(video.get("baseHeight") or alto)
            cliente.peticion(
                "SetSceneItemTransform",
                {
                    "sceneName": escena,
                    "sceneItemId": item_id,
                    "sceneItemTransform": {
                        "positionX": 0.0,
                        "positionY": 0.0,
                        "alignment": 5,
                        "boundsType": "OBS_BOUNDS_STRETCH",
                        "boundsAlignment": 0,
                        "boundsWidth": float(base_ancho),
                        "boundsHeight": float(base_alto),
                    },
                },
            )

        return {
            "version": version.get("obsVersion", "?"),
            "websocket": version.get("obsWebSocketVersion", "?"),
            "escena": escena,
            "fuente": fuente,
            "url": url_overlay,
        }


class GestorOBS:
    """Aplica la fuente de OBS en segundo plano y guarda el estado."""

    def __init__(self):
        self._lock = threading.Lock()
        self._detener = None
        self._hilo = None
        self.estado = {
            "activo": False,
            "conectado": False,
            "mensaje": "Desactivado",
            "detalle": {},
        }

    def _publicar(self, **cambios):
        with self._lock:
            self.estado.update(cambios)
            self.estado["detalle"] = dict(self.estado.get("detalle") or {})

    def obtener_estado(self):
        with self._lock:
            return json.loads(json.dumps(self.estado))

    def configurar(self, config, url_overlay):
        self.detener()
        config = config or {}

        if not config.get("activo"):
            self._publicar(
                activo=False,
                conectado=False,
                mensaje="Desactivado",
                detalle={},
            )
            return

        parar = threading.Event()
        self._detener = parar
        self._hilo = threading.Thread(
            target=self._bucle,
            args=(dict(config), url_overlay, parar),
            name="obs-websocket",
            daemon=True,
        )
        self._hilo.start()

    def _bucle(self, config, url_overlay, parar):
        espera = 2
        self._publicar(
            activo=True,
            conectado=False,
            mensaje="Conectando con OBS...",
            detalle={},
        )

        while not parar.is_set():
            try:
                detalle = aplicar(config, url_overlay)
            except Exception as error:
                log.warning("No se pudo aplicar la fuente en OBS: %s", error)
                self._publicar(
                    activo=True,
                    conectado=False,
                    mensaje=str(error),
                    detalle={},
                )
                if parar.wait(min(espera, 30)):
                    return
                espera = min(espera * 2, 60)
                continue

            self._publicar(
                activo=True,
                conectado=True,
                mensaje="Fuente '%s' lista en la escena '%s'."
                % (detalle.get("fuente"), detalle.get("escena")),
                detalle=detalle,
            )
            log.info(
                "OBS: fuente '%s' actualizada en la escena '%s'.",
                detalle.get("fuente"),
                detalle.get("escena"),
            )
            return

    def probar(self, config):
        detalle = probar(config)
        self._publicar(
            activo=True,
            conectado=True,
            mensaje="Conexión con OBS correcta.",
            detalle=detalle,
        )
        return detalle

    def aplicar_ahora(self, config, url_overlay):
        detalle = aplicar(config, url_overlay)
        self._publicar(
            activo=True,
            conectado=True,
            mensaje="Fuente '%s' lista en la escena '%s'."
            % (detalle.get("fuente"), detalle.get("escena")),
            detalle=detalle,
        )
        return detalle

    def detener(self):
        parar = self._detener
        self._detener = None
        if parar is not None:
            parar.set()
        hilo = self._hilo
        self._hilo = None
        if hilo is not None and hilo.is_alive():
            hilo.join(timeout=2)

    def cerrar(self):
        self.detener()
        self._publicar(
            activo=False,
            conectado=False,
            mensaje="Cerrado",
            detalle={},
        )
