import json
import websocket
import os
import sys
import threading
import traceback
import logging
import flask.cli
from flask import Flask, render_template
from flask_socketio import SocketIO
from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw

# --- PARCHE DEFINITIVO ANTI-CRASH PARA WINDOWS ---
f_null = open(os.devnull, 'w')
sys.stdout = f_null
sys.stderr = f_null

flask.cli.show_server_banner = lambda *args: None
logging.getLogger('werkzeug').setLevel(logging.ERROR)
# -------------------------------------------------

if getattr(sys, 'frozen', False):
    directorio_base = os.path.dirname(sys.executable)
else:
    directorio_base = os.path.dirname(os.path.abspath(__file__))

ruta_config = os.path.join(directorio_base, 'config.json')
ruta_templates = os.path.join(directorio_base, 'templates')
ruta_contador = os.path.join(directorio_base, 'contador.txt') # <--- Ruta del archivo de guardado

# --- SISTEMA DE GUARDADO ---
def cargar_contador():
    try:
        with open(ruta_contador, 'r') as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return 0 # Si es la primera vez o el archivo está vacío, arranca en 0

def guardar_contador(valor):
    try:
        with open(ruta_contador, 'w') as f:
            f.write(str(valor))
    except Exception:
        pass
# ---------------------------

try:
    with open(ruta_config, 'r') as file:
        config = json.load(file)
        KICK_CHATROOM_ID = config["chatroom_id"]
        USUARIOS_PERMITIDOS = config["usuarios_permitidos"]
except Exception as e:
    with open(os.path.join(directorio_base, "error_config.txt"), "w") as f:
        f.write(f"Error cargando config.json: {e}")
    sys.exit()

app = Flask(__name__, template_folder=ruta_templates)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Cargamos el contador apenas inicia el programa
contador = cargar_contador()

def escuchar_chat_kick():
    global contador
    def on_message(ws, message):
        global contador
        datos = json.loads(message)
        
        if datos.get("event") == "App\\Events\\ChatMessageEvent":
            chat_data = json.loads(datos.get("data", "{}"))
            sender = chat_data.get("sender", {})
            usuario = sender.get("username", "").strip().lower()
            
            if usuario not in USUARIOS_PERMITIDOS:
                return

            contenido = chat_data.get("content", "").strip().lower()
            partes = contenido.split()
            
            if not partes:
                return
                
            comando = partes[0]
            cantidad = 1 
            
            if len(partes) > 1:
                try:
                    cantidad = int(partes[1])
                except ValueError:
                    pass

            actualizar_pantalla = False

            if comando == "!sumar":
                contador += cantidad
                actualizar_pantalla = True
            elif comando == "!restar":
                contador -= cantidad
                actualizar_pantalla = True
            elif comando == "!nset":
                if len(partes) > 1:
                    try:
                        contador = int(partes[1])
                        actualizar_pantalla = True
                    except ValueError:
                        pass

            if actualizar_pantalla:
                guardar_contador(contador) # <--- Guardamos en el TXT cada vez que cambia
                socketio.emit('actualizar', {'valor': contador})

    def on_open(ws):
        suscripcion = {
            "event": "pusher:subscribe",
            "data": {
                "auth": "",
                "channel": f"chatrooms.{KICK_CHATROOM_ID}.v2"
            }
        }
        ws.send(json.dumps(suscripcion))

    url = "wss://ws-us2.pusher.com/app/32cbd69e4b950bf97679?protocol=7&client=js&version=7.6.0&flash=false"
    ws = websocket.WebSocketApp(url, on_open=on_open, on_message=on_message)
    ws.run_forever()


# --- RUTAS DE LA WEB ---
@app.route('/')
def index():
    # Le mandamos el valor actual a la página apenas se conecta OBS
    return render_template('contador.html', valor_inicial=contador)
# -----------------------


# --- FUNCIONES DEL ICONO DEL RELOJ ---
def crear_icono_imagen():
    imagen = Image.new('RGB', (64, 64), color=(83, 252, 24))
    dibujo = ImageDraw.Draw(imagen)
    dibujo.rectangle((16, 16, 48, 48), fill=(0, 0, 0))
    return imagen

def cerrar_aplicacion(icon, item):
    icon.stop()
    os._exit(0) 

def iniciar_servidor_web():
    try:
        socketio.start_background_task(escuchar_chat_kick)
        socketio.run(app, host='127.0.0.1', port=5000, debug=False, use_reloader=False, allow_unsafe_werkzeug=True)
    except Exception as e:
        ruta_error = os.path.join(directorio_base, "error_servidor.txt")
        with open(ruta_error, "w") as f:
            f.write("Fallo al iniciar el servidor web:\n")
            f.write(traceback.format_exc())


if __name__ == '__main__':
    hilo_servidor = threading.Thread(target=iniciar_servidor_web, daemon=True)
    hilo_servidor.start()

    menu = Menu(MenuItem('Salir', cerrar_aplicacion))
    icono = Icon("Contador Kick", crear_icono_imagen(), "Contador Kick", menu)
    
    icono.run()