#!/bin/bash
# Instalador de Contador Kick para Linux.
#
# Crea un entorno virtual en .venv e instala las dependencias del programa.
# Después, arrancalo con ./iniciar.sh

set -u

cd "$(dirname "$0")" || exit 1

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "No se encontro '$PYTHON'."
    echo "Instala Python 3.8 o superior y volve a intentar."
    exit 1
fi

if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
    echo "Se necesita Python 3.8 o superior. Version encontrada:"
    "$PYTHON" --version
    exit 1
fi

if ! "$PYTHON" -c 'import venv' >/dev/null 2>&1; then
    echo "Falta el modulo venv."
    echo "En Debian/Ubuntu: sudo apt install python3-venv"
    exit 1
fi

echo "Creando el entorno virtual en .venv ..."
if ! "$PYTHON" -m venv .venv; then
    echo "No se pudo crear el entorno virtual."
    echo "En Debian/Ubuntu suele faltar: sudo apt install python3-venv"
    exit 1
fi

echo "Instalando dependencias ..."
if ! ./.venv/bin/python -m pip install --upgrade pip >/dev/null 2>&1; then
    echo "Aviso: no se pudo actualizar pip; se continua con la version instalada."
fi

if ! ./.venv/bin/python -m pip install -r requirements.txt; then
    echo "No se pudieron instalar las dependencias."
    echo "Revisa la conexion a Internet o el gestor de paquetes de tu distribucion."
    exit 1
fi

echo
echo "Listo. Para arrancar el programa:"
echo "  ./iniciar.sh"
