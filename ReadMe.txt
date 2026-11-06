# Contador Kick

Contador en vivo para OBS controlado desde el chat de Kick. El programa escucha el chat, procesa comandos de usuarios autorizados y actualiza un número en pantalla mediante un servidor web local (Flask + Socket.IO).

Incluye **perfiles de juego**: podés tener un contador distinto para cada juego y cambiar entre ellos en caliente, sin cerrar la aplicación ni tocar OBS.

Para una guía simple, paso a paso, mirá el [Manual de usuario](Manual%20de%20usuario.md).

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

En Linux también podés usar `./iniciar.sh`.

En Linux, la ventana de escritorio necesita GTK3 y PyGObject (en Linux Mint suelen venir instalados; si no, mirá **Ventana de escritorio** más abajo).

El programa queda en segundo plano con un icono en la bandeja del sistema (verde y negro). Desde ahí podés:

- **Abrir ventana**: muestra la ventana de escritorio (ver abajo).
- Ver el perfil activo.
- Cambiar de perfil con el submenú **Cambiar perfil**.
- Abrir **Administrar perfiles** en el navegador.
- Abrir el overlay, reiniciar el contador actual o salir.

---

## Ventana de escritorio (Linux)

En Linux, además de la bandeja, el programa abre una ventana compacta pensada para dejar en una esquina de la pantalla. Incluye:

- El valor actual del contador.
- Un menú desplegable con los perfiles de juego y un botón **+** para crear uno nuevo (se crea y se activa al instante).
- Un campo para escribir la cantidad y los botones **−** y **+** para restar o sumar esa cantidad al perfil activo.

La ventana se coloca automáticamente en la esquina inferior derecha y queda siempre visible sobre otras ventanas. Se puede arrastrar a otra esquina si preferís.

Al cerrar la ventana con la **X** aparece una pregunta:

- **Cerrar solo la ventana**: oculta la ventana, pero el contador, el chat y el overlay siguen funcionando. Podés volver a abrirla desde **Abrir ventana** en la bandeja.
- **Cerrar la aplicación**: cierra todo (ventana, bandeja, servidor web y chat).
- **Cancelar**: no hace nada.

Si preferís trabajar solo con la bandeja, cerrá la ventana eligiendo **Cerrar solo la ventana**. La ventana se puede volver a abrir desde el icono de la bandeja en cualquier momento.

En Windows la ventana no está disponible y se mantiene únicamente el icono de la bandeja.

### Requisitos de GTK en Linux

La ventana usa GTK3 a través de PyGObject. En Linux Mint / Debian / Ubuntu:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1
```

Si GTK no está instalado, el programa sigue funcionando solo con la bandeja del sistema.

---

## Configuración (`config.json`)

El archivo `config.json` debe estar junto a `app.py` (o junto al `.exe`). Se puede editar con el Bloc de notas.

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
    "overlay": { ... }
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
| `overlay` | Estilos del número en pantalla (ver abajo). |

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

- **Ventana de escritorio:** menú de perfiles en la ventana (Linux).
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

---

## Registro de errores

Los eventos y errores se guardan en `contador.log` (rotativo: 1 MB por archivo y 3 copias). Si la configuración falla, también se crea `error_config.txt` y se muestra un cuadro de diálogo en Windows.

La conexión con Kick se reconecta automáticamente con espera progresiva si se cae.

---

## Compilar el ejecutable

El `.spec` incluye `templates/` y un `config.json` por defecto. El `config.json` que esté junto al ejecutable tiene prioridad, así que podés editarlo sin recompilar.

### Windows

```bash
pip install -r requirements-build.txt
pyinstaller app.spec
```

El ejecutable se genera en `dist/ContadorKick.exe`.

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
- Si usás el `.exe`, no lo muevas solo: tiene que estar junto a `config.json` (o usar el incluido). Los archivos `contador.txt` y `perfiles.json` se crean a su lado.
- La página de administración está en `http://127.0.0.1:5000/perfiles`. Si configuraste `api_token`, ingresalo en la sección **Token de API** de esa página.
