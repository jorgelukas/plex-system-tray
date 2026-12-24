#!/usr/bin/python3
import subprocess
import sys
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree

from PySide6.QtCore import QLockFile, QStandardPaths, QThread, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

SERVICE = "plexmediaserver.service"
PREFS = "/var/lib/plexmediaserver/Library/Application Support/Plex Media Server/Preferences.xml"


def command(*args, timeout=120):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Operação cancelada.")
    return result.stdout.strip()


def read_token():
    # Only the isolated interpreter runs as the Plex account.
    token = command("/usr/bin/pkexec", "--user", "plex", "/usr/bin/python3", "-I", "-c",
                    "import xml.etree.ElementTree as ET; "
                    f"print(ET.parse({PREFS!r}).getroot().get('PlexOnlineToken', ''))")
    if not token:
        raise RuntimeError("Vincule o servidor à sua conta no Plex Web.")
    return token


def request(path, token):
    connection = HTTPConnection("127.0.0.1", 32400, timeout=10)
    try:
        connection.request("GET", path, headers={"X-Plex-Token": token, "Accept": "application/xml"})
        response = connection.getresponse()
        if response.status in (401, 403):
            raise PermissionError("O Plex recusou o acesso. Verifique a conta do servidor.")
        if not 200 <= response.status < 300:
            raise RuntimeError(f"Plex respondeu com HTTP {response.status}.")
        return response.read()
    finally:
        connection.close()


def refresh(token):
    sections = ElementTree.fromstring(request("/library/sections", token)).findall("Directory")
    if not sections:
        raise RuntimeError("Nenhuma biblioteca encontrada no Plex.")
    failed = []
    for section in sections:
        key = quote(section.attrib["key"], safe="")
        try:
            request(f"/library/sections/{key}/refresh", token)
        except PermissionError:
            raise
        except (OSError, RuntimeError):
            failed.append(section.get("title", key))
    if failed:
        raise RuntimeError("Falha ao solicitar a varredura de " + ", ".join(failed))
    return f"Varredura solicitada para {len(sections)} biblioteca(s)."


class Worker(QThread):
    def __init__(self, action, token):
        super().__init__()
        self.action = action
        self.token = token
        self.error = self.message = ""
        self.state = "unknown"

    def run(self):
        try:
            if self.action == "refresh":
                self.token = self.token or read_token()
                self.message = refresh(self.token)
            elif self.action in ("start", "stop"):
                command("/usr/bin/systemctl", self.action, SERVICE)
                self.message = "Plex iniciado." if self.action == "start" else "Plex desligado."
        except Exception as exc:
            if isinstance(exc, PermissionError):
                self.token = None
            self.error = str(exc)
        try:
            self.state = command("/usr/bin/systemctl", "show", "-p", "ActiveState",
                                 "--value", SERVICE, timeout=5)
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            pass


class Tray(QSystemTrayIcon):
    def __init__(self):
        super().__init__(QIcon(str(Path(__file__).with_name("plex.svg"))))
        self.worker = self.token = None
        self.menu = QMenu()
        self.status = self.menu.addAction("Plex • Verificando…")
        self.status.setEnabled(False)
        self.menu.addSeparator()
        self.web = self.menu.addAction("Abrir Plex Web", self.open_web)
        self.scan = self.menu.addAction("Atualizar mídias de todas as bibliotecas", lambda: self.run("refresh"))
        self.menu.addSeparator()
        self.start = self.menu.addAction("Iniciar Plex", lambda: self.run("start"))
        self.stop = self.menu.addAction("Desligar Plex", lambda: self.run("stop"))
        self.menu.addSeparator()
        self.exit = self.menu.addAction("Sair da bandeja", QApplication.quit)
        self.setContextMenu(self.menu)
        self.activated.connect(self.activate)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.run)
        self.timer.start(10000)
        self.show()
        self.run()

    def activate(self, reason):
        if reason == self.ActivationReason.Trigger:
            self.open_web()

    def open_web(self):
        QDesktopServices.openUrl(QUrl("http://127.0.0.1:32400/web"))

    def label(self, text):
        self.status.setText("Plex • " + text)
        self.setToolTip(self.status.text())

    def run(self, action="status"):
        if self.worker:
            if action != "status" and self.worker.action == "status":
                QTimer.singleShot(100, lambda: self.run(action))
            return
        if action != "status":
            for item in (self.scan, self.start, self.stop, self.exit):
                item.setEnabled(False)
            self.label({"start": "Iniciando…", "stop": "Desligando…", "refresh": "Solicitando varredura…"}[action])
        self.worker = Worker(action, self.token)
        self.worker.finished.connect(self.done)
        self.worker.start()

    def done(self):
        job = self.worker
        self.worker = None
        self.token = job.token
        self.label({"active": "Ativo", "inactive": "Desligado", "failed": "Falha",
                    "activating": "Iniciando…", "deactivating": "Desligando…"}.get(job.state, "Estado desconhecido"))
        self.stop.setEnabled(job.state == "active")
        self.scan.setEnabled(job.state == "active")
        self.start.setEnabled(job.state in ("inactive", "failed"))
        self.exit.setEnabled(True)
        job.deleteLater()
        if job.error:
            QMessageBox.warning(None, "Plex", job.error)
        elif job.message:
            self.showMessage("Plex", job.message)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(QStandardPaths.writableLocation(QStandardPaths.RuntimeLocation) + "/plex-tray.lock")
    if not lock.tryLock(0):
        return 0
    tray = Tray()
    app.aboutToQuit.connect(lambda: tray.worker.wait() if tray.worker else None)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
