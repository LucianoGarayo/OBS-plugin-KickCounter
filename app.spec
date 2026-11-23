# -*- mode: python ; coding: utf-8 -*-

import os
import sys

# PyInstaller solo usa el icono al generar un .exe de Windows.
_icono = 'icono.ico' if sys.platform == 'win32' and os.path.exists('icono.ico') else None


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('templates', 'templates'),
        ('config.example.json', '.'),
    ],
    hiddenimports=[
        'engineio.async_drivers.threading',
        'simple_websocket',
        'ui_desktop',
        'ui_tk',
        'hotkeys',
        'obs_client',
    ] + (
        ['tkinter', 'tkinter.ttk', 'tkinter.messagebox', 'tkinter.simpledialog', 'pynput.keyboard']
        if sys.platform == 'win32' or sys.platform == 'darwin'
        else ['Xlib']
    ),
    hookspath=[],
    hooksconfig={
        # En Linux, PyGObject (gi) se usa para el icono de la bandeja.
        # No empaquetamos todos los iconos/temas/traducciones de GTK:
        # el sistema ya los tiene y eso hace la compilación mucho más rápida.
        'gi': {
            'icons': [],
            'themes': [],
            'languages': [],
        },
    },
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ContadorKick',
    icon=_icono,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
