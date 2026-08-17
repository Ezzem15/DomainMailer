# -*- mode: python ; coding: utf-8 -*-
# PyInstaller Spec file for DomainMailer (Windows Desktop x64)

import os
import sys
from pathlib import Path

block_cipher = None

project_root = os.path.abspath(os.path.dirname(__file__))
src_dir = os.path.join(project_root, "src")

# Data files to bundle
datas = []

# If assets directory exists, bundle it
assets_dir = os.path.join(project_root, "assets")
if os.path.exists(assets_dir):
    datas.append((assets_dir, "assets"))

# Binaries and hidden imports
hiddenimports = [
    "sqlalchemy",
    "sqlalchemy.sql.default_comparator",
    "sqlalchemy.ext.baked",
    "keyring",
    "keyring.backends",
    "keyring.backends.Windows",
    "httpx",
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
]

# Excluded packages to keep bundle clean and minimal
excludes = [
    "tkinter",
    "unittest",
    "test",
    "tests",
    "pytest",
    "matplotlib",
    "scipy",
    "numpy",
]

a = Analysis(
    [os.path.join(src_dir, "domain_mailer", "__main__.py")],
    pathex=[src_dir],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DomainMailer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Windowed GUI application
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(assets_dir, "icon.ico") if os.path.exists(os.path.join(assets_dir, "icon.ico")) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="DomainMailer",
)
