#!/bin/bash
# Arranca Contador Kick usando el entorno virtual si existe.

cd "$(dirname "$0")" || exit 1

if [ -x ".venv/bin/python" ]; then
    PYTHON=".venv/bin/python"
elif [ -x ".venv-build/bin/python" ]; then
    PYTHON=".venv-build/bin/python"
else
    PYTHON="python3"
fi

echo "Arrancando Contador Kick..."
exec "$PYTHON" app.py
