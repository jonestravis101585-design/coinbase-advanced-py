"""Private, read-only Coinbase connection check for a Linux Codespace."""

import json
import logging
import secrets
import sys
import threading
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from requests import RequestException

from coinbase import jwt_generator
from coinbase.rest import RESTClient

PORT = 8765
PAGE = Path(__file__).with_name("tablet.html").read_text(encoding="utf-8")


class CheckError(ValueError):
    """A message safe to show to the person checking their connection."""


def read_private_client():
    # termios is available in the Linux Codespace. Import here so the offline
    # HTTP and permission tests can also run on Windows.
    import termios

    if not sys.stdin.isatty():
        raise CheckError("Open an interactive Codespaces terminal for hidden input.")
    fd = sys.stdin.fileno()
    original = termios.tcgetattr(fd)
    hidden = original.copy()
    hidden[3] &= ~(termios.ECHO | termios.ECHONL)
    termios.tcsetattr(fd, termios.TCSAFLUSH, hidden)
    try:
        print(
            "Hidden input is ready. Paste the complete View-only Coinbase key JSON, "
            "press Return, then type DONE on a new line and press Return.",
            flush=True,
        )
        lines = []
        size = 0
        for line in sys.stdin:
            if line.strip() == "DONE":
                break
            size += len(line)
            if size <= 16384:
                lines.append(line)
        else:
            raise CheckError("Key entry cancelled.")
        if size > 16384:
            raise CheckError("Expected one Coinbase key JSON.")
        try:
            key = json.loads("".join(lines))
            name = key.get("name") or key["id"]
            secret = key["privateKey"]
            if not isinstance(name, str) or not name.strip():
                raise ValueError()
            jwt_generator.build_rest_jwt(
                "GET api.coinbase.com/api/v3/brokerage/key_permissions", name, secret
            )
            return RESTClient(api_key=name, api_secret=secret, timeout=10)
        except Exception:
            raise CheckError(
                "Could not read the key. Use a Coinbase ECDSA key JSON."
            ) from None
    finally:
        termios.tcsetattr(fd, termios.TCSAFLUSH, original)


def check_connection(client):
    permissions = client.get_api_key_permissions().to_dict()
    if (
        permissions.get("can_view") is not True
        or permissions.get("can_trade") is not False
        or permissions.get("can_transfer") is not False
        or any(
            flag.startswith("can_") and flag != "can_view" and value is not False
            for flag, value in permissions.items()
        )
    ):
        raise CheckError(
            "Coinbase did not confirm a View-only key. Restart with View enabled "
            "and all other permissions disabled."
        )
    accounts = getattr(client.get_accounts(limit=1), "accounts", None)
    if not isinstance(accounts, list):
        raise CheckError(
            "Coinbase returned an unreadable account list. Try the check again."
        )
    if not accounts:
        return "View-only access verified. Coinbase returned an empty account list."
    return "View-only access verified. Coinbase returned an account."


def make_handler(client, session_code):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Keep request data out of terminal logs.

        def page(self, status=200, title="Check your connection", message=""):
            body = (
                PAGE.replace("{{title}}", escape(title))
                .replace("{{message}}", escape(message))
                .encode("utf-8")
            )
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                "base-uri 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/":
                self.page(404, "Page not found")
                return
            self.page()

        def do_POST(self):
            if self.path != "/check":
                self.page(404, "Page not found")
                return
            length = self.headers.get("Content-Length", "")
            if (
                not length.isascii()
                or not length.isdecimal()
                or len(length) > 3
                or self.headers.get_content_type()
                != "application/x-www-form-urlencoded"
            ):
                self.page(400, "Invalid form")
                return
            supplied = self.rfile.read(int(length))
            if not secrets.compare_digest(supplied, b"code=" + session_code):
                self.page(
                    403,
                    "Check the session code",
                    "Use the code shown in your running terminal.",
                )
                return
            try:
                with lock:
                    result = check_connection(client)
            except CheckError as error:
                self.page(403, "Check incomplete", str(error))
            except RequestException as error:
                response = error.response
                if response is not None and response.status_code in {401, 403}:
                    self.page(
                        403,
                        "Coinbase denied access",
                        "Check the key, portfolio access and any IP restrictions in Coinbase.",
                    )
                else:
                    self.page(
                        502,
                        "Coinbase unavailable",
                        "Try the check again when Coinbase is available.",
                    )
            except Exception:
                self.page(
                    502, "Check incomplete", "Coinbase access could not be verified."
                )
            else:
                self.page(200, "Connected", result)

    return Handler


def main():
    # The SDK normally logs HTTP error bodies, which may contain account data.
    logging.getLogger("coinbase.RESTClient").disabled = True
    if sys.platform != "linux":
        sys.exit("Run this launcher in your Linux Codespace.")
    code = f"{secrets.randbelow(10**12):012d}"
    try:
        client = read_private_client()
        with client.session, ThreadingHTTPServer(
            ("127.0.0.1", PORT), make_handler(client, code.encode("ascii"))
        ) as server:
            print(
                f"Session code: {code}\nOpen private port {PORT} in a browser tab. Ctrl+C ends this session.",
                flush=True,
            )
            server.serve_forever()
    except CheckError as error:
        sys.exit(str(error))
    except OSError:
        sys.exit(
            "Could not open the terminal or listener. Close any previous session and try again."
        )
    except KeyboardInterrupt:
        print("\nSession ended.")


if __name__ == "__main__":
    main()
