#!/usr/bin/env bash
#
# Compila Contador Kick como ejecutable de Linux (Linux Mint XFCE).
#
# Uso:
#   ./compilar_linux.sh
#   ./compilar_linux.sh --sin-dependencias
#
# El resultado queda en dist/ContadorKick junto con config.json.
#
set -Eeuo pipefail

DIRECTORIO="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIRECTORIO"

NOMBRE_APP="ContadorKick"
ENTORNO="$DIRECTORIO/.venv-build"
DIRECTORIO_COMPILACION="$DIRECTORIO/.build-linux"
PYTHON="${PYTHON:-python3}"
INSTALAR_DEPENDENCIAS=1

uso() {
    cat <<'EOF'
Compila Contador Kick para Linux Mint XFCE.

Opciones:
  --sin-dependencias   No intenta instalar paquetes del sistema con apt.
  -h, --help           Muestra esta ayuda.

Variables:
  PYTHON               Intérprete de Python a usar (por defecto: python3).

Ejemplo:
  ./compilar_linux.sh
EOF
}

para_cada_argumento() {
    for argumento in "$@"; do
        case "$argumento" in
            --sin-dependencias)
                INSTALAR_DEPENDENCIAS=0
                ;;
            -h|--help)
                uso
                exit 0
                ;;
            *)
                printf 'Opción desconocida: %s\n\n' "$argumento" >&2
                uso >&2
                exit 2
                ;;
        esac
    done
}

mensaje() {
    printf '\n\033[1;32m==>\033[0m %s\n' "$*"
}

aviso() {
    printf '\n\033[1;33mAdvertencia:\033[0m %s\n' "$*" >&2
}

error() {
    printf '\n\033[1;31mError:\033[0m %s\n' "$*" >&2
    exit 1
}

para_cada_argumento "$@"

# -------------------------------------------------
# Comprobaciones básicas
# -------------------------------------------------
[[ "$(uname -s)" == "Linux" ]] || error "Este script es solo para Linux."

if [[ "${EUID}" -eq 0 ]]; then
    error "No ejecutes este script como root. Usá tu usuario normal; si hace falta, el script pedirá sudo."
fi

[[ -f "$DIRECTORIO/app.py" ]] || error "No se encontró app.py en $DIRECTORIO."
[[ -f "$DIRECTORIO/app.spec" ]] || error "No se encontró app.spec en $DIRECTORIO."
[[ -f "$DIRECTORIO/requirements-build.txt" ]] || error "No se encontró requirements-build.txt."
[[ -d "$DIRECTORIO/templates" ]] || error "No se encontró la carpeta templates/."
[[ -f "$DIRECTORIO/config.example.json" ]] || error "No se encontró config.example.json."

command -v "$PYTHON" >/dev/null 2>&1 \
    || error "No se encontró '$PYTHON'. Instalá Python 3 y volvé a intentar."

"$PYTHON" - <<'PY' || error "Se requiere Python 3.8 o superior."
import sys
raise SystemExit(0 if sys.version_info >= (3, 8) else 1)
PY

# -------------------------------------------------
# Dependencias del sistema (GTK/AppIndicator para la bandeja)
# -------------------------------------------------
if [[ "$INSTALAR_DEPENDENCIAS" -eq 1 ]]; then
    if command -v apt-get >/dev/null 2>&1 && command -v dpkg-query >/dev/null 2>&1; then
        PAQUETES=(
            python3-venv
            python3-gi
            python3-tk
            gir1.2-gtk-3.0
            gir1.2-ayatanaappindicator3-0.1
            libayatana-appindicator3-1
            xfce4-indicator-plugin
        )

        FALTANTES=()
        for paquete in "${PAQUETES[@]}"; do
            if ! dpkg-query -W -f='${Status}' "$paquete" 2>/dev/null \
                | grep -q 'install ok installed'; then
                FALTANTES+=("$paquete")
            fi
        done

        if [[ "${#FALTANTES[@]}" -gt 0 ]]; then
            mensaje "Instalando dependencias del sistema: ${FALTANTES[*]}"

            if command -v sudo >/dev/null 2>&1; then
                sudo apt-get update
                sudo apt-get install -y "${FALTANTES[@]}"
            else
                error "Faltan paquetes y no se encontró sudo. Instalá manualmente: apt install ${FALTANTES[*]}"
            fi
        else
            mensaje "Las dependencias del sistema ya están instaladas."
        fi
    else
        aviso "No se detectó apt-get. Se omite la instalación de paquetes del sistema."
        aviso "Si la bandeja no funciona, instalá: python3-venv python3-gi python3-tk gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 libayatana-appindicator3-1 xfce4-indicator-plugin"
    fi
else
    mensaje "Instalación de dependencias del sistema omitida (--sin-dependencias)."
fi

# -------------------------------------------------
# Entorno virtual de compilación
# -------------------------------------------------
# Se usa --system-site-packages para que PyInstaller pueda encontrar
# PyGObject (gi), que en Linux Mint viene instalado por apt y no por pip.
if [[ ! -d "$ENTORNO" ]]; then
    mensaje "Creando entorno virtual de compilación en .venv-build..."
    "$PYTHON" -m venv --system-site-packages "$ENTORNO" \
        || error "No se pudo crear el entorno virtual. Instalá python3-venv."
elif ! grep -q '^include-system-site-packages = true' "$ENTORNO/pyvenv.cfg" 2>/dev/null; then
    mensaje "Recreando el entorno virtual para incluir los paquetes del sistema..."
    rm -rf "$ENTORNO"
    "$PYTHON" -m venv --system-site-packages "$ENTORNO" \
        || error "No se pudo crear el entorno virtual. Instalá python3-venv."
fi

PYTHON_VENV="$ENTORNO/bin/python"

[[ -x "$PYTHON_VENV" ]] || error "El entorno virtual no tiene un intérprete válido."

"$PYTHON_VENV" -m pip --version >/dev/null 2>&1 \
    || error "El entorno virtual no tiene pip. Instalá python3-venv y volvé a intentar."

mensaje "Actualizando pip, setuptools y wheel..."
"$PYTHON_VENV" -m pip install --upgrade pip setuptools wheel

mensaje "Instalando dependencias de compilación..."
"$PYTHON_VENV" -m pip install --upgrade -r requirements-build.txt

# -------------------------------------------------
# Compilación con PyInstaller
# -------------------------------------------------
mensaje "Limpiando compilaciones anteriores..."
rm -rf "$DIRECTORIO_COMPILACION"
rm -f "$DIRECTORIO/dist/$NOMBRE_APP"

mensaje "Compilando $NOMBRE_APP con PyInstaller..."
"$PYTHON_VENV" -m PyInstaller \
    --noconfirm \
    --clean \
    --workpath "$DIRECTORIO_COMPILACION" \
    --distpath "$DIRECTORIO/dist" \
    app.spec

BINARIO="$DIRECTORIO/dist/$NOMBRE_APP"
[[ -f "$BINARIO" ]] || error "PyInstaller terminó pero no se generó $BINARIO."

chmod +x "$BINARIO"

# El ejecutable incluye un config.example.json de respaldo, pero el que está
# junto al binario tiene prioridad y es el que el usuario puede editar.
if [[ ! -f "$DIRECTORIO/dist/config.json" ]]; then
    cp "$DIRECTORIO/config.example.json" "$DIRECTORIO/dist/config.json"
fi

if [[ -f "$DIRECTORIO/README.md" ]]; then
    cp -f "$DIRECTORIO/README.md" "$DIRECTORIO/dist/README.md"
fi

mensaje "¡Listo!"
cat <<EOF

Ejecutable generado:
  $BINARIO

Archivos para distribuir:
  dist/$NOMBRE_APP
  dist/config.json
  dist/README.md

Para ejecutarlo:
  ./dist/$NOMBRE_APP

El overlay queda disponible en:
  http://127.0.0.1:5000
  http://127.0.0.1:5000/perfiles
  http://127.0.0.1:5000/configuracion

Notas:
  - Editá dist/config.json o usá la página de configuración para cambiar el
    canal, los usuarios, los atajos y los estilos.
  - contador.txt, perfiles.json, contador.log y la carpeta copias/ se crean
    junto al ejecutable.
  - Si el icono de la bandeja no aparece, agregá el plugin "Indicator"
    (xfce4-indicator-plugin) al panel de XFCE.

EOF
