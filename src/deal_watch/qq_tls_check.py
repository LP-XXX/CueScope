"""Exercise the real binding socket against a secure, in-process loopback gateway."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtNetwork import (
    QHostAddress,
    QSsl,
    QSslCertificate,
    QSslConfiguration,
    QSslKey,
    QSslSocket,
)
from PySide6.QtWebSockets import QWebSocketServer

from .ui.qq_binding import BindingThread, binding_tls_ready


def check_encrypted_binding(folder: Path) -> dict:
    if not binding_tls_ready():
        raise RuntimeError("Secure QQ binding backend unavailable")
    root = QSslCertificate((folder / "root.pem").read_bytes())
    cert = QSslCertificate((folder / "server.pem").read_bytes())
    key = QSslKey((folder / "server.key").read_bytes(), QSsl.KeyAlgorithm.Rsa)
    if root.isNull() or cert.isNull() or key.isNull():
        raise ValueError("Invalid loopback fixture")
    original = QSslConfiguration.defaultConfiguration()
    server_config = QSslConfiguration(original)
    server_config.setLocalCertificate(cert)
    server_config.setPrivateKey(key)
    # Only the client authenticates its peer in both the fixture and the QQ protocol.
    server_config.setPeerVerifyMode(QSslSocket.PeerVerifyMode.VerifyNone)
    try:
        for trusted in (False, True):
            client_config = QSslConfiguration(original)
            if trusted:
                client_config.setCaCertificates([root])
            client_config.setPeerVerifyMode(QSslSocket.PeerVerifyMode.VerifyPeer)
            QSslConfiguration.setDefaultConfiguration(client_config)
            _exercise_gateway(server_config, trusted)
    finally:
        QSslConfiguration.setDefaultConfiguration(original)
    return {"backend": QSslSocket.activeBackend(), "bound": True, "untrusted_rejected": True}


def _exercise_gateway(configuration, trusted):
    server = QWebSocketServer("CueScope loopback", QWebSocketServer.SslMode.SecureMode)
    server.setSslConfiguration(configuration)
    if not server.listen(QHostAddress.SpecialAddress.LocalHost, 0):
        raise RuntimeError("Cannot open WSS loopback fixture")
    url = f"wss://127.0.0.1:{server.serverPort()}"
    peers, identified, matches, failures = [], [], [], []

    class LocalBinding(BindingThread):
        def run(self):
            self._listen(url, "QQBot synthetic")

    def accept():
        peer = server.nextPendingConnection()
        peers.append(peer)

        def reply(raw):
            packet = json.loads(raw)
            if packet.get("op") == 2 and packet.get("d", {}).get("token") == "QQBot synthetic":
                identified.append(True)
                peer.sendTextMessage(json.dumps({"op": 0, "t": "READY", "s": 1, "d": {}}))

        peer.textMessageReceived.connect(reply)
        peer.sendTextMessage(json.dumps({"op": 10, "d": {"heartbeat_interval": 45000}}))

    def answer(code):
        peers[0].sendTextMessage(json.dumps({"op": 0, "t": "C2C_MESSAGE_CREATE",
            "d": {"author": {"user_openid": "local-fixture"}, "content": code}}))

    loop = QEventLoop()
    deadline = QTimer()
    deadline.setSingleShot(True)
    deadline.timeout.connect(loop.quit)
    worker = LocalBinding("fixture", "unused", "user")
    server.newConnection.connect(accept)
    worker.ready.connect(answer)
    worker.matched.connect(matches.append)
    worker.failed.connect(failures.append)
    worker.finished.connect(loop.quit)
    deadline.start(12000)
    worker.start()
    try:
        loop.exec()
    finally:
        worker.cancelled.set()
        worker.wait()
        deadline.stop()
        server.close()
    if trusted and (matches != ["local-fixture"] or identified != [True]):
        raise RuntimeError("Verified WSS loopback did not complete QQ pairing")
    if not trusted and (peers or identified or matches or not any("TLS 证书" in reason for reason in failures)):
        raise RuntimeError("Untrusted WSS peer was not rejected during certificate verification")
