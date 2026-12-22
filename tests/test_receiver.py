import getpass
import grp
import os
from pathlib import Path
import socket
import ssl
import subprocess
import tempfile
import time
import unittest

from jinja2 import Environment, FileSystemLoader, StrictUndefined
import yaml


ROOT = Path(__file__).resolve().parents[1]


def available_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


class ReceiverTest(unittest.TestCase):
    def test_server_authenticated_tls(self) -> None:
        self.check_delivery(mutual_tls=False)

    def test_mutual_tls(self) -> None:
        self.check_delivery(mutual_tls=True)

    def check_delivery(self, mutual_tls: bool) -> None:
        with tempfile.TemporaryDirectory(prefix="rsyslog-receiver-") as directory:
            base = Path(directory)
            certificate = base / "server.pem"
            key = base / "server.key"
            self.openssl(
                "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                "-keyout", str(key), "-out", str(certificate), "-days", "1",
                "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost",
            )
            ca = base / "ca.pem"
            if mutual_tls:
                ca.write_bytes(certificate.read_bytes())
                self.openssl(
                    "req", "-newkey", "rsa:2048", "-nodes",
                    "-keyout", str(base / "client.key"),
                    "-out", str(base / "client.csr"), "-subj", "/CN=client",
                )
                self.openssl(
                    "x509", "-req", "-in", str(base / "client.csr"),
                    "-CA", str(ca), "-CAkey", str(key), "-CAcreateserial",
                    "-out", str(base / "client.pem"), "-days", "1",
                )

            work = base / "work"
            work.mkdir()
            remote = base / "remote"
            remote.mkdir()
            port = available_port()
            local_port = available_port()
            defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
            defaults.update(
                rsyslog_receiver_cert_dir=str(base),
                rsyslog_receiver_cert_file=str(certificate),
                rsyslog_receiver_key_file=str(key),
                rsyslog_receiver_ca_file=str(ca),
                rsyslog_receiver_work_dir=str(work),
                rsyslog_receiver_log_dir=str(remote),
                rsyslog_receiver_log_dir_owner=getpass.getuser(),
                rsyslog_receiver_log_dir_group=grp.getgrgid(os.getgid()).gr_name,
                rsyslog_receiver_port=port,
                rsyslog_receiver_allow_client_cert_validation=mutual_tls,
            )
            environment = Environment(
                loader=FileSystemLoader(ROOT / "templates"),
                undefined=StrictUndefined,
            )
            environment.filters["bool"] = bool
            config = base / "rsyslog.conf"
            local_log = base / "local.log"
            config.write_text(
                environment.get_template("rsyslog-main.conf.j2").render(defaults)
                + "\n"
                + environment.get_template("rsyslog-receiver.conf.j2").render(defaults)
                + f'\ninput(type="imtcp" address="127.0.0.1" port="{local_port}")\n'
                + f'action(type="omfile" file="{local_log}" template="RemoteLogFormat" '
                + f'fileOwner="{getpass.getuser()}" fileGroup="{grp.getgrgid(os.getgid()).gr_name}")\n'
            )
            command = [os.environ.get("RSYSLOGD", "rsyslogd")]
            if os.environ.get("RSYSLOG_MODULE_PATH"):
                command.extend(["-M", os.environ["RSYSLOG_MODULE_PATH"]])
            command.extend(["-f", str(config)])
            validation = subprocess.run(
                [*command, "-N1"], capture_output=True, text=True, check=False,
            )
            self.assertEqual(validation.returncode, 0, validation.stderr)

            with (base / "daemon.log").open("w+") as output:
                process = subprocess.Popen(
                    [*command, "-n", "-i", str(base / "rsyslog.pid")],
                    stdout=output, stderr=output,
                )
                try:
                    context = ssl.create_default_context(cafile=str(certificate))
                    if mutual_tls:
                        context.load_cert_chain(base / "client.pem", base / "client.key")
                    deadline = time.monotonic() + 5
                    while True:
                        try:
                            connection = socket.create_connection(("127.0.0.1", port), timeout=1)
                            break
                        except ConnectionRefusedError:
                            if process.poll() is not None or time.monotonic() >= deadline:
                                output.seek(0)
                                self.fail(f"Receiver did not start:\n{output.read()}")
                            time.sleep(0.05)
                    with context.wrap_socket(connection, server_hostname="localhost") as client:
                        client.sendall(
                            b"<14>1 2026-12-22T12:00:00Z sender testapp - - - forwarding-test-remote\n"
                        )
                    with socket.create_connection(("127.0.0.1", local_port), timeout=2) as client:
                        client.sendall(
                            b"<14>1 2026-12-22T12:00:00Z local testapp - - - forwarding-test-local\n"
                        )
                    deadline = time.monotonic() + 5
                    while time.monotonic() < deadline:
                        files = list(remote.glob("sender/testapp/*.log"))
                        if files and local_log.exists():
                            if "forwarding-test-remote" in files[0].read_text():
                                break
                        time.sleep(0.05)
                    self.assertEqual(len(files), 1)
                    self.assertIn("forwarding-test-remote", files[0].read_text())
                    self.assertIn("forwarding-test-local", local_log.read_text())
                    self.assertNotIn("forwarding-test-remote", local_log.read_text())
                    self.assertFalse((remote / "local").exists())

                    if mutual_tls:
                        unauthenticated = ssl.create_default_context(cafile=str(certificate))
                        with socket.create_connection(("127.0.0.1", port), timeout=2) as raw:
                            try:
                                with unauthenticated.wrap_socket(raw, server_hostname="localhost") as client:
                                    client.sendall(
                                        b"<14>1 2026-12-22T12:00:00Z sender testapp - - - rejected-client\n"
                                    )
                                    self.assertEqual(client.recv(1), b"")
                            except (ssl.SSLError, ConnectionResetError):
                                pass
                        self.assertNotIn("rejected-client", files[0].read_text())
                    else:
                        self.assertFalse(ca.exists())
                finally:
                    process.terminate()
                    process.wait(timeout=5)

    def openssl(self, *arguments: str) -> None:
        subprocess.run(["openssl", *arguments], capture_output=True, check=True)


if __name__ == "__main__":
    unittest.main()
