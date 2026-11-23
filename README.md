# Contador Kick

Contador en vivo para OBS controlado desde el chat de Kick. El programa escucha el chat, procesa comandos de usuarios autorizados y actualiza un número en pantalla mediante un servidor web local (Flask + Socket.IO).

Incluye **perfiles de juego**: podés tener un contador distinto para cada juego y cambiar entre ellos en caliente, sin cerrar la aplicación ni tocar OBS.

También incluye:

- Página de configuración con **vista previa del overlay** en el navegador.
- **Atajos de teclado globales** para sumar, restar y reiniciar.
- **Integración con OBS WebSocket** para crear o actualizar la fuente Navegador.
- **Copias de seguridad automáticas**, exportación e importación.
- **Asistente de configuración** la primera vez.
- Ventana de escritorio en Linux (GTK) y en Windows/macOS (Tkinter).

Para una guía simple, paso a paso, mirá el [Manual de usuario](Manual%20de%20usuario.md).

---

## Instalador para Windows 10 y 11

El instalador incluye el ejecutable, `config.json`, este README y el manual. Pregunta en qué carpeta instalarlo y crea los accesos directos y el desinstalador.

- Carpeta por defecto: `%LOCALAPPDATA%\Programs\Contador Kick` (no requiere permisos de administrador).
- El programa escribe `contador.txt`, `perfiles.json`, `contador.log` y `copias/` junto al ejecutable, así que la carpeta elegida tiene que ser escribible por el usuario. El instalador rechaza `Program Files` y la carpeta de Windows.
- Opciones: acceso directo en el escritorio e inicio automático con Windows.
- Al desinstalar se conservan los datos del contador, los perfiles y las copias.

Para generarlo hace falta compilar el `.exe` en Windows y tener Inno Setup 6 o 7. Mirá **Compilar el ejecutable → Windows**.

---

## Requisitos

- Python 3.8 o superior.
- Instalar dependencias:

```bash
pip install -r requirements.txt
```

- Ejecutar:

```bash
python app.py
```

En Linux también podés usar `./iniciar.sh`. Si descomprimiste el paquete
`ContadorKick-Linux.zip`, ejecutá primero `./instalar.sh`: crea el entorno
virtual e instala las dependencias solo, y después `./iniciar.sh` usa ese
entorno.

En Linux, la ventana de escritorio necesita GTK3 y PyGObject (en Linux Mint suelen venir instalados; si no, mirá **Ventana de escritorio** más abajo). En Windows y macOS se usa Tkinter, que viene incluido con Python.

Los atajos globales usan `python-xlib` en Linux y `pynput` en Windows/macOS; `pip install -r requirements.txt` instala el que corresponde. Si no están disponibles, el resto del programa funciona igual.

El programa queda en segundo plano con un icono en la bandeja del sistema (verde y negro). Desde ahí podés:

- **Abrir ventana**: muestra la ventana de escritorio (ver abajo).
- Ver el perfil activo.
- Cambiar de perfil con el submenú **Cambiar perfil**.
- Abrir **Administrar perfiles** en el navegador.
- Abrir **Configuración** y el **Asistente de configuración**.
- **Crear copia de seguridad**.
- Abrir el overlay, reiniciar el contador actual o salir.

---

## Ventana de escritorio (Linux, Windows y macOS)

El programa abre una ventana compacta pensada para dejar en una esquina de la pantalla. En Linux usa GTK y en Windows/macOS usa Tkinter; si una interfaz no está disponible, prueba la otra. Incluye:

- El valor actual del contador.
- Un menú desplegable con los perfiles de juego y un botón **+** para crear uno nuevo (se crea y se activa al instante).
- Un campo para escribir la cantidad y los botones **−** y **+** para restar o sumar esa cantidad al perfil activo.
- Botones **Ajustes**, **Overlay** y **Asistente** para abrir esas páginas en el navegador.

La ventana se coloca automáticamente en la esquina inferior derecha y queda siempre visible sobre otras ventanas. Se puede arrastrar a otra esquina si preferís.

Al cerrar la ventana con la **X** aparece una pregunta:

- **Cerrar solo la ventana**: oculta la ventana, pero el contador, el chat y el overlay siguen funcionando. Podés volver a abrirla desde **Abrir ventana** en la bandeja.
- **Cerrar la aplicación**: cierra todo (ventana, bandeja, servidor web y chat).
- **Cancelar**: no hace nada.

Si preferís trabajar solo con la bandeja, cerrá la ventana eligiendo **Cerrar solo la ventana**. La ventana se puede volver a abrir desde el icono de la bandeja en cualquier momento.

### Requisitos de GTK en Linux

La ventana usa GTK3 a través de PyGObject. En Linux Mint / Debian / Ubuntu:

```bash
sudo apt install python3-gi python3-tk gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

`python3-tk` es opcional: se usa como respaldo si GTK no está disponible. Si ninguna interfaz está instalada, el programa sigue funcionando solo con la bandeja del sistema.

---

## Configuración (`config.json`)

El archivo `config.json` debe estar junto a `app.py` (o junto al `.exe`). Se puede editar con el Bloc de notas. En el repositorio el modelo sin datos se llama `config.example.json`: si falta `config.json`, el programa usa ese archivo como base y recién crea `config.json` al guardar desde la interfaz.

```json
{
    "chatroom_id": 98636290,
    "channel": "",
    "usuarios_permitidos": ["usuario1", "usuario2"],
    "host": "127.0.0.1",
    "puerto": 5000,
    "api_token": "",
    "permitir_negativos": true,
    "max_cambio": 100000,
    "perfil_inicial": "Principal",
    "mostrar_perfil": false,
    "asistente_completado": true,
    "overlay": { ... },
    "hotkeys": { ... },
    "obs": { ... },
    "copias": { "maximo": 20 }
}
```

| Campo | Descripción |
|---|---|
| `chatroom_id` | ID del chat de Kick. Si está presente, se usa directamente. |
| `channel` | Nombre del canal de Kick (sin `@`). Si no hay `chatroom_id`, el programa lo busca automáticamente. |
| `usuarios_permitidos` | Lista de usuarios que pueden usar comandos. Se pasan a minúsculas automáticamente. |
| `host` | Dirección del servidor web. Por defecto `127.0.0.1` (solo local). |
| `puerto` | Puerto del servidor web. Si está ocupado, se prueba el siguiente automáticamente. |
| `api_token` | Opcional. Si se define, la API HTTP exige el token. |
| `permitir_negativos` | Si es `false`, el contador nunca baja de 0. |
| `max_cambio` | Máximo que se puede sumar o restar por comando. |
| `perfil_inicial` | Nombre del primer perfil que se crea si todavía no existe `perfiles.json`. Por defecto `Principal`. |
| `mostrar_perfil` | Si es `true`, el overlay muestra el nombre del perfil activo encima del número. |
| `asistente_completado` | Si es `false`, el asistente se abre solo al iniciar. |
| `overlay` | Estilos del número en pantalla (ver abajo). |
| `hotkeys` | Atajos globales (ver **Atajos de teclado globales**). |
| `obs` | Conexión con OBS WebSocket (ver **Integración con OBS WebSocket**). |
| `copias.maximo` | Cantidad máxima de copias de seguridad que se conservan. |

### Obtener el `chatroom_id` manualmente

1. Abrí `https://kick.com/api/v2/channels/TU_CANAL`.
2. Buscá con Ctrl+F la palabra `chatroom`.
3. Copiá el número que aparece en `id` (sin comillas).

También podés dejar `chatroom_id` vacío y completar `channel` con el nombre del canal para que se resuelva solo.

---

## Perfiles de juego

Cada perfil tiene su propio contador. Al cambiar de perfil, el overlay se actualiza al instante y OBS no necesita reiniciarse.

Los perfiles se guardan en `perfiles.json`, que se crea automáticamente. La primera vez se crea el perfil indicado en `perfil_inicial` usando el valor actual de `contador.txt`.

### Formas de cambiar de perfil

- **Ventana de escritorio:** menú de perfiles en la ventana (Linux, Windows y macOS).
- **Bandeja del sistema:** menú **Cambiar perfil** (los perfiles aparecen como opciones con tilde).
- **Página web:** `http://127.0.0.1:5000/perfiles` (también desde **Administrar perfiles** en la bandeja).
- **Chat:** `!perfil NombreDelPerfil` (solo usuarios permitidos).
- **API HTTP:** `POST /api/profiles` con `{"accion": "switch", "nombre": "..."}`.

Desde la página web podés agregar, activar, renombrar y borrar perfiles. No se puede borrar el perfil activo: primero cambiá a otro.

Ejemplo de `perfiles.json`:

```json
{
    "activo": "Minecraft",
    "perfiles": {
        "Minecraft": { "contador": 12 },
        "Elden Ring": { "contador": 3 }
    }
}
```

> `contador.txt` se sigue actualizando como espejo del perfil activo por compatibilidad, pero la fuente de verdad es `perfiles.json`.

---

## Comandos del chat

Solo los usuarios de `usuarios_permitidos` pueden usarlos. `num` es un número entero opcional.

| Comando | Acción |
|---|---|
| `!sumar` o `!sumar num` | Suma 1 o el número indicado al perfil activo. |
| `!restar` o `!restar num` | Resta 1 o el número indicado al perfil activo. |
| `!nset num` | Establece el contador del perfil activo en un número exacto. |
| `!reset` | Vuelve el contador del perfil activo a 0. |
| `!perfil nombre` | Cambia al perfil indicado (sin distinguir mayúsculas). |

Los cambios se guardan automáticamente en `perfiles.json` y se recuperan al iniciar.

---

## Overlay en OBS

1. En OBS, en el panel de Fuentes, hacé clic en `+` y elegí **Navegador** (Browser).
2. En el campo **URL** escribí:

```
http://127.0.0.1:5000
```

3. Ajustá el tamaño y la posición de la fuente a gusto.

Si el puerto 5000 estaba ocupado, el programa usa otro y lo muestra en `contador.log` y en el menú del icono al abrir el overlay.

### Personalización por URL

Podés sobrescribir el estilo sin editar `config.json` usando parámetros en la URL. La ruta `/overlay` es equivalente a `/`.

```
http://127.0.0.1:5000/overlay?color=%23ff0000&size=160&prefijo=Muertes:%20&horizontal=center&vertical=bottom
```

| Parámetro | Ejemplo | Descripción |
|---|---|---|
| `color` | `%23ff0000` | Color del texto (el `#` va como `%23`). |
| `contorno` | `%23000000` | Color del contorno. |
| `fondo` | `transparent` o `%23000000` | Fondo del overlay. |
| `size` | `160` | Tamaño de fuente en píxeles (8 a 1000). |
| `family` | `Impact` | Tipografía. |
| `prefijo` | `Muertes:%20` | Texto antes del número. |
| `sufijo` | `%20pts` | Texto después del número. |
| `horizontal` | `left`, `center`, `right` | Alineación horizontal. |
| `vertical` | `top`, `middle`, `bottom` | Alineación vertical. |
| `animacion` | `true` / `false` | Animación al cambiar el número. |
| `miles` | `true` / `false` | Separador de miles. |
| `mostrar_perfil` | `true` / `false` | Muestra u oculta el nombre del perfil activo. |

Para mostrar el nombre del perfil de forma permanente, agregá `"mostrar_perfil": true` en el nivel principal de `config.json` (no dentro de `overlay`).

### Opciones en `config.json`

```json
"overlay": {
    "color": "#ffffff",
    "contorno": "#000000",
    "font_size": 120,
    "font_family": "Arial Black",
    "prefijo": "",
    "sufijo": "",
    "separador_miles": true,
    "animacion": true,
    "horizontal": "left",
    "vertical": "top",
    "fondo": "transparent"
}
```

---

## Página de configuración y vista previa

Abrí `http://127.0.0.1:5000/configuracion` (también desde **Configuración** en la bandeja o **Ajustes** en la ventana).

La página permite:

- Cambiar el canal, los usuarios permitidos, el token y los límites del contador.
- Editar colores, tipografía, tamaño, prefijo, sufijo y posición del overlay con **vista previa en vivo**.
- Configurar atajos globales y la integración con OBS.
- Crear copias, exportar, importar y restaurar respaldos.

Los cambios de estilo se aplican al instante en las fuentes de OBS que ya estén abiertas. Los cambios de `host` o `puerto` necesitan reiniciar el programa.

El token de API y la contraseña de OBS nunca se muestran. Si dejás esos campos vacíos, se conserva el valor guardado; para borrarlos, marcá las casillas **Quitar**.

---

## Atajos de teclado globales

En la página de configuración, marcá **Activar atajos globales** y completá las combinaciones. El formato es:

```text
<ctrl>+<alt>+up
<ctrl>+<alt>+down
<ctrl>+<alt>+0
<ctrl>+<alt>+F8
```

También podés elegir cuánto suma o resta cada atajo con **Cantidad por atajo**.

- Linux: usa `python-xlib` sobre X11. En Wayland pueden no funcionar.
- Windows/macOS: usa `pynput`.
- Si una combinación ya está en uso por otro programa, probá con otra.

---

## Integración con OBS WebSocket

Permite que el programa cree o actualice solo la fuente Navegador.

En OBS:

1. **Herramientas → Configuración de WebSocket**.
2. Habilitá el servidor.
3. Anotá el puerto (por defecto `4455`) y la contraseña.

En la página de configuración, dentro de **Integración con OBS**:

- **Servidor:** `127.0.0.1` si OBS está en la misma computadora.
- **Puerto WebSocket:** normalmente `4455`.
- **Contraseña de OBS:** la misma que configuraste en OBS.
- **Escena:** opcional. Si queda vacía, se usa la escena al aire.
- **Nombre de la fuente:** por defecto `Contador Kick`.
- **Ancho y alto:** tamaño de la fuente.

Usá **Probar conexión** para verificar y **Aplicar ahora** para crear o actualizar la fuente. Si marcás **Crear o actualizar la fuente al iniciar**, se hace automáticamente al abrir el programa.

La integración usa OBS WebSocket v5 y no necesita instalar ninguna librería extra.

---

## Copias de seguridad, exportar e importar

Las copias se guardan en la carpeta `copias/`, junto al programa. Incluyen los perfiles y la configuración.

Se crea una copia automáticamente:

- Al iniciar.
- Antes de guardar la configuración.
- Antes de importar un respaldo.
- Antes de restaurar una copia.

Por defecto se conservan las últimas 20. Podés cambiarlo con `copias.maximo`.

Desde la página de configuración podés:

- **Crear copia ahora**.
- **Exportar** un archivo JSON.
- **Importar** un archivo exportado o una copia.
- **Restaurar** una copia de la lista.

Desde la bandeja también está **Crear copia de seguridad**.

> Los respaldos incluyen el token de API y la contraseña de OBS. Guardalos en un lugar privado.

---

## Asistente de configuración

Es una guía de tres pasos que se abre sola la primera vez (cuando `asistente_completado` es `false`).

También se puede abrir desde:

- La bandeja: **Asistente de configuración**.
- La ventana: botón **Asistente**.
- El navegador: `http://127.0.0.1:5000/configuracion?asistente=1`

Pasos:

1. Canal y permisos.
2. Estilo del overlay con vista previa.
3. Atajos, OBS y copias (opcional).

Al presionar **Finalizar** se guarda todo y el asistente no vuelve a abrirse solo.

---

## API HTTP (Stream Deck, scripts, bots)

El servidor local expone una API sencilla:

```bash
# Consultar el valor y el perfil activo
curl http://127.0.0.1:5000/api/counter

# Establecer un valor exacto en el perfil activo
curl -X POST http://127.0.0.1:5000/api/counter \
     -H "Content-Type: application/json" \
     -d '{"valor": 50}'

# Sumar o restar
curl -X POST http://127.0.0.1:5000/api/counter \
     -H "Content-Type: application/json" \
     -d '{"delta": 5}'

# Reiniciar el perfil activo
curl -X POST http://127.0.0.1:5000/api/counter \
     -H "Content-Type: application/json" \
     -d '{"accion": "reset"}'
```

### Perfiles

```bash
# Listar perfiles
curl http://127.0.0.1:5000/api/profiles

# Crear un perfil (opcionalmente activarlo o darle un valor inicial)
curl -X POST http://127.0.0.1:5000/api/profiles \
     -H "Content-Type: application/json" \
     -d '{"nombre": "Minecraft", "activar": true, "contador": 0}'

# Cambiar de perfil
curl -X POST http://127.0.0.1:5000/api/profiles \
     -H "Content-Type: application/json" \
     -d '{"accion": "switch", "nombre": "Minecraft"}'

# Renombrar
curl -X POST http://127.0.0.1:5000/api/profiles \
     -H "Content-Type: application/json" \
     -d '{"accion": "rename", "nombre": "Minecraft", "nuevo_nombre": "Minecraft Hardcore"}'

# Borrar (no puede ser el perfil activo)
curl -X POST http://127.0.0.1:5000/api/profiles \
     -H "Content-Type: application/json" \
     -d '{"accion": "delete", "nombre": "Minecraft Hardcore"}'
```

Si configuraste `api_token`, agregá el encabezado `X-API-Token: TU_TOKEN` o el parámetro `?token=TU_TOKEN`.

### Configuración, estado y respaldos

```bash
# Ver la configuración (los secretos vienen vacíos)
curl http://127.0.0.1:5000/api/config

# Guardar configuración (mismos campos que config.json)
curl -X POST http://127.0.0.1:5000/api/config \
     -H "Content-Type: application/json" \
     -d '{"channel": "tucanal", "overlay": {"color": "#53fc18"}}'

# Estado del chat, atajos y OBS
curl http://127.0.0.1:5000/api/estado

# Probar OBS / aplicar la fuente
curl -X POST http://127.0.0.1:5000/api/obs/probar \
     -H "Content-Type: application/json" \
     -d '{"obs": {"host": "127.0.0.1", "puerto": 4455, "password": ""}}'

curl -X POST http://127.0.0.1:5000/api/obs/aplicar \
     -H "Content-Type: application/json" \
     -d '{"obs": {"host": "127.0.0.1", "puerto": 4455, "password": ""}}'

# Exportar e importar un respaldo
curl -OJ http://127.0.0.1:5000/api/exportar

curl -X POST http://127.0.0.1:5000/api/importar \
     -H "Content-Type: application/json" \
     --data-binary @ContadorKick-respaldo.json

# Copias de seguridad
curl http://127.0.0.1:5000/api/copias
curl -X POST http://127.0.0.1:5000/api/copias/crear
curl -X POST http://127.0.0.1:5000/api/copias/restaurar \
     -H "Content-Type: application/json" \
     -d '{"nombre": "respaldo-20260101-120000-000000.json"}'
```

---

## Registro de errores

Los eventos y errores se guardan en `contador.log` (rotativo: 1 MB por archivo y 3 copias). Si la configuración falla, también se crea `error_config.txt` y se muestra un cuadro de diálogo en Windows.

La conexión con Kick se reconecta automáticamente con espera progresiva si se cae.

---

## Pruebas automatizadas

La suite usa `pytest` y no necesita OBS ni conexión a Internet: todas las pruebas
trabajan sobre un directorio temporal y nunca tocan `config.json`, `perfiles.json`
ni `contador.txt`.

```bash
python -m venv .venv-win
.venv-win\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

En Linux:

```bash
python3 -m venv .venv-build
.venv-build/bin/activate
pip install -r requirements-dev.txt
pytest
```

Cubre la normalización de configuración, los perfiles de juego, los comandos del
chat, las copias de seguridad, la API HTTP (incluida la autorización por token),
el cliente de OBS WebSocket y el análisis de atajos.

---

## Compilar el ejecutable

El `.spec` incluye `templates/` y `config.example.json` como configuración por defecto. El `config.json` que esté junto al ejecutable tiene prioridad, así que podés editarlo sin recompilar.

### Windows

Requisitos: Windows 10/11 de 64 bits, Python 3.12 e [Inno Setup 6 o 7](https://jrsoftware.org/isdl.php).

1. Abrí una consola en la carpeta del proyecto.
2. Ejecutá:

   ```bat
   compilar_windows.bat
   ```

El script crea el entorno `.venv-win`, instala `requirements-build.txt`, genera `dist\ContadorKick.exe` con `app.spec` y compila `instalador_windows.iss` con Inno Setup. El resultado es `dist\ContadorKick-Instalador-1.0.0.exe`.

Si solo querés el ejecutable portátil:

```bat
py -3 -m venv .venv-win
.venv-win\Scripts\activate
pip install -r requirements-build.txt
pyinstaller app.spec
```

El ejecutable queda en `dist\ContadorKick.exe` y necesita `config.json` al lado (el script lo copia desde `config.example.json`). `icono.ico` se usa como icono del `.exe` y del instalador.

### Linux Mint XFCE

```bash
./compilar_linux.sh
```

El script instala las dependencias del sistema que falten (con `sudo`), crea un entorno virtual de compilación, instala `requirements-build.txt` y ejecuta PyInstaller. El resultado queda en `dist/ContadorKick` junto con `dist/config.json`.

Si no querés que intente instalar paquetes del sistema:

```bash
./compilar_linux.sh --sin-dependencias
```

Para la bandeja del sistema en XFCE se usa el plugin **Indicator** (`xfce4-indicator-plugin`). Si el icono no aparece, agregalo al panel.

---

## Notas

- El servidor escucha solo en `127.0.0.1` por defecto. No lo expongas a Internet sin cambiar `host` y `api_token`.
- Es posible que Windows Firewall pida permiso la primera vez. Aceptá solo para redes privadas.
- Si usás el `.exe`, no lo muevas solo: tiene que estar junto a `config.json` (o usar el incluido). Los archivos `contador.txt`, `perfiles.json` y la carpeta `copias/` se crean a su lado.
- La página de administración está en `http://127.0.0.1:5000/perfiles`. La configuración completa está en `http://127.0.0.1:5000/configuracion`. Si configuraste `api_token`, ingresalo en la sección **Token de API**.
