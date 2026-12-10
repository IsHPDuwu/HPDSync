import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QStandardPaths, QUrl
from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon
from RinUI import RinUIWindow
from RinUI.core.config import RINUI_PATH

from bridge.app_bridge import AppBridge

ROOT = Path(__file__).resolve().parent
RESOURCES = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))


def create_window(app, bridge, silent):
    tray_available = QSystemTrayIcon.isSystemTrayAvailable()
    rin = RinUIWindow(shared_engine=False)
    rin.engine.addImportPath(str(RINUI_PATH))
    context = rin.engine.rootContext()
    context.setContextProperty('ThemeManager', rin.theme_manager)
    context.setContextProperty('backendBridge', bridge)
    context.setContextProperty('hasTray', tray_available)
    rin.engine.load(QUrl.fromLocalFile(str((RESOURCES / 'ui' / 'MainWindow.qml').resolve())))
    if not rin.engine.rootObjects():
        raise RuntimeError('Cannot load HPDSync QML')
    window = rin.engine.rootObjects()[0]
    rin.root_window = window
    rin.windows = [window]
    rin.theme_manager.set_window(window)
    rin._window_handle_setup()

    def show():
        window.showNormal()
        window.raise_()
        window.requestActivate()

    tray = None
    if tray_available:
        icon = app.style().standardIcon(QStyle.StandardPixmap.SP_DriveHDIcon)
        tray = QSystemTrayIcon(icon, app)
        tray.setToolTip('HPDSync')
        menu = QMenu()
        menu.addAction('Open HPDSync', show)
        menu.addAction('Quit', bridge.quit)
        tray.setContextMenu(menu)
        tray.menu = menu
        tray.activated.connect(lambda reason: show() if reason in (
            QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick
        ) else None)
        tray.show()
    if not silent:
        window.show()
    elif tray is None:
        print('HPDSync: system tray unavailable; continuing without a window.', file=sys.stderr)
    return rin, tray


def release_window(rin, tray):
    if tray is not None:
        tray.hide()
    rin.release()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def main():
    parser = argparse.ArgumentParser(description='HPDSync desktop backup')
    parser.add_argument('--silent', action='store_true', help='Start in the system tray without opening a window')
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setApplicationName('HPDSync')
    app.setQuitOnLastWindowClosed(False)
    data = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    env = (data if getattr(sys, 'frozen', False) else ROOT) / '.env'
    bridge = AppBridge(data, env)
    bridge.requestQuit.connect(app.quit)
    try:
        rin, tray = create_window(app, bridge, args.silent)
        try:
            return app.exec()
        finally:
            release_window(rin, tray)
    finally:
        bridge.shutdown()


if __name__ == '__main__':
    raise SystemExit(main())
