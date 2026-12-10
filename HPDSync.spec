# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = collect_all('RinUI')
datas.append(('ui', 'ui'))

qt_modules = (
    'QtQml', 'QtQuick', 'QtQuickControls2', 'QtWidgets', 'QtGui', 'QtCore', 'QtSvg', 'QtNetwork',
)
unused_qt_modules = (
    'QtWebEngineCore', 'QtWebEngineWidgets', 'QtWebEngineQuick', 'QtWebChannel', 'QtWebSockets',
    'QtMultimedia', 'QtMultimediaWidgets',
    'Qt3DCore', 'Qt3DRender', 'Qt3DInput', 'Qt3DLogic', 'Qt3DExtras',
    'QtPositioning', 'QtLocation', 'QtBluetooth', 'QtNfc', 'QtSensors', 'QtSerialPort',
    'QtPdf', 'QtPdfWidgets', 'QtSql', 'QtTest', 'QtCharts', 'QtDataVisualization',
)


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports + [f'PySide6.{module}' for module in qt_modules],
    hookspath=['packaging/hooks'],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'unittest', 'pdb'] + [f'PySide6.{module}' for module in unused_qt_modules],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='HPDSync',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='HPDSync',
)
