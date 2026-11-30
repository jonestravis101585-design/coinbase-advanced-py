import os
import subprocess
import sys
import threading
import unittest
from contextlib import contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import Mock

import requests_mock
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from coinbase.rest import RESTClient
from coinbase.rest.types.data_api_types import GetAPIKeyPermissionsResponse
from examples.coinbase_agent import tablet

VIEW_ONLY = {"can_view": True, "can_trade": False, "can_transfer": False}


@contextmanager
def serve(client):
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), tablet.make_handler(client, b"000000000123")
    ) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        connection = HTTPConnection(*server.server_address, timeout=5)
        try:
            yield connection
        finally:
            connection.close()
            server.shutdown()
            thread.join()


def submit(connection, path="/check", body=b"code=000000000123"):
    connection.request(
        "POST", path, body, {"Content-Type": "application/x-www-form-urlencoded"}
    )
    response = connection.getresponse()
    return response.status, response.read()


class TabletTests(unittest.TestCase):
    def test_only_two_authenticated_coinbase_reads_and_redacted_result(self):
        key = (
            ec.generate_private_key(ec.SECP256R1())
            .private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
            .decode()
        )
        client = RESTClient(api_key="offline-key", api_secret=key, timeout=10)
        root = "https://api.coinbase.com/api/v3/brokerage"
        with requests_mock.Mocker(session=client.session) as transport, serve(
            client
        ) as connection:
            transport.get(root + "/key_permissions", json=VIEW_ONLY)
            transport.get(
                root + "/accounts?limit=1",
                complete_qs=True,
                json={"accounts": [{"uuid": "private-account-id"}]},
            )
            status, body = submit(connection)
            self.assertEqual(status, 200)
            self.assertIn(b"View-only access verified", body)
            self.assertNotIn(b"private-account-id", body)
            self.assertEqual(
                [r.method for r in transport.request_history], ["GET", "GET"]
            )
            self.assertTrue(
                all(
                    r.headers["Authorization"].startswith("Bearer ")
                    for r in transport.request_history
                )
            )

    def test_refuses_missing_malformed_or_elevated_permissions_before_list(self):
        client = Mock()
        variants = [
            {},
            {"can_view": True},
            VIEW_ONLY | {"can_view": False},
            VIEW_ONLY | {"can_trade": True},
            VIEW_ONLY | {"can_trade": "false"},
            VIEW_ONLY | {"can_transfer": None},
            VIEW_ONLY | {"can_transfer": True},
            VIEW_ONLY | {"can_manage": True},
        ]
        for flags in variants:
            with self.subTest(flags=flags):
                client.get_api_key_permissions.return_value = (
                    GetAPIKeyPermissionsResponse(flags.copy())
                )
                with self.assertRaises(tablet.CheckError):
                    tablet.check_connection(client)
                client.get_accounts.assert_not_called()

    def test_landing_page_and_invalid_submissions_make_no_api_calls(self):
        client = Mock()
        with serve(client) as connection:
            connection.request("GET", "/")
            response = connection.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertNotIn(b"000000000123", response.read())
            for path, body in [
                ("/trade", b""),
                ("/transfer", b""),
                ("/check", b"code=000"),
                ("/check", b"code=000000000123&tool=create_order"),
            ]:
                self.assertIn(submit(connection, path, body)[0], (403, 404))
        self.assertEqual(client.mock_calls, [])

    def test_empty_list_and_upstream_failure(self):
        client = Mock()
        client.get_api_key_permissions.return_value = GetAPIKeyPermissionsResponse(
            dict(VIEW_ONLY)
        )
        client.get_accounts.return_value.accounts = []
        with serve(client) as connection:
            self.assertIn(b"empty account list", submit(connection)[1])
            client.get_accounts.side_effect = tablet.RequestException("private-value")
            status, body = submit(connection)
            self.assertEqual(status, 502)
            self.assertNotIn(b"private-value", body)
            self.assertNotIn(b"View-only access verified", body)

    @unittest.skipUnless(
        sys.platform == "linux", "The private prompt runs in Linux Codespaces"
    )
    def test_hidden_multiline_paste_restores_echo_and_redacts_bad_key(self):
        import pty
        import select
        import termios

        master, slave = pty.openpty()
        try:
            with subprocess.Popen(
                [sys.executable, "-m", "examples.coinbase_agent.tablet"],
                stdin=slave,
                stdout=slave,
                stderr=slave,
            ) as process:
                try:
                    self.assertTrue(select.select([master], [], [], 10)[0])
                    self.assertIn(b"Hidden input is ready", os.read(master, 2048))
                    self.assertFalse(termios.tcgetattr(slave)[3] & termios.ECHO)
                    os.write(
                        master,
                        b'{\n"id":"offline",\n"privateKey":"PRIVATE-MARKER"\n}\nDONE\n',
                    )
                    self.assertNotEqual(process.wait(timeout=10), 0)
                    output = os.read(master, 4096)
                    self.assertIn(b"Could not read the key", output)
                    self.assertNotIn(b"PRIVATE-MARKER", output)
                    self.assertTrue(termios.tcgetattr(slave)[3] & termios.ECHO)
                finally:
                    process.kill()
        finally:
            os.close(master)
            os.close(slave)
