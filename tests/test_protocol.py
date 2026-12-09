import importlib.util
import base64
import hashlib
import os
from pathlib import Path
import socket
import struct
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'runtime'))
spec = importlib.util.spec_from_file_location('smoke', ROOT / 'runtime/smoke-test.py')
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


class RFBTests(unittest.TestCase):
    def test_password_authentication_with_fixed_challenge(self):
        # Protocol fixture: secret padded to 8 bytes, bit-reversed DES key.
        DES = smoke.DES
        client, server = socket.socketpair()
        client.settimeout(2)
        server.settimeout(2)
        errors = []
        def peer():
            try:
                with server:
                    server.sendall(b'RFB 003.008\n')
                    self.assertEqual(smoke.recv_exact(server, 12), b'RFB 003.008\n')
                    server.sendall(b'\x01\x02')
                    self.assertEqual(smoke.recv_exact(server, 1), b'\x02')
                    server.sendall(bytes(range(16)))
                    expected = DES.new(bytes.fromhex('cea6c64ea62e0000'), DES.MODE_ECB).encrypt(bytes(range(16)))
                    self.assertEqual(smoke.recv_exact(server, 16), expected)
                    server.sendall(b'\0'*4)
                    self.assertEqual(smoke.recv_exact(server, 1), b'\x01')
                    server.sendall(struct.pack('>HH16sI', 1440, 900, b'\0'*16, 4) + b'test')
            except BaseException as error:
                errors.append(error)
        thread = threading.Thread(target=peer)
        thread.start()
        try:
            with client:
                self.assertEqual(smoke.authenticate(client, b'secret'), (1440, 900))
        finally:
            thread.join(3)
        if errors:
            raise errors[0]

    def test_refuses_unauthenticated_vnc(self):
        client, server = socket.socketpair()
        client.settimeout(2)
        with client, server:
            server.sendall(b'RFB 003.008\n\x02\x01\x02')
            with self.assertRaisesRegex(RuntimeError, 'not enforced'):
                smoke.authenticate(client, b'secret')

    def test_rejects_truncated_protocol_message(self):
        client, server = socket.socketpair()
        with client:
            server.sendall(b'RFB')
            server.close()
            with self.assertRaises(ConnectionError):
                smoke.authenticate(client, b'secret')

    def test_framebuffer_reads_complete_raw_rectangle(self):
        client, server = socket.socketpair()
        client.settimeout(2)
        # One 2x2 rectangle in the requested 32-bit pixel format.
        with client, server:
            server.sendall(struct.pack('>BBH', 0, 0, 1)
                           + struct.pack('>HHHHi', 0, 0, 2, 2, 0)
                           + bytes(range(16)))
            smoke.check_pixels(client, 2, 2)
            self.assertEqual(smoke.recv_exact(server, 20)[0], 0)
            self.assertEqual(smoke.recv_exact(server, 8), struct.pack('>BBHi', 2, 0, 1, 0))
            self.assertEqual(smoke.recv_exact(server, 10), struct.pack('>BBHHHH', 3, 0, 0, 0, 2, 2))

    def test_framebuffer_rejects_unrequested_encoding(self):
        client, server = socket.socketpair()
        client.settimeout(2)
        with client, server:
            server.sendall(struct.pack('>BBH', 0, 0, 1)
                           + struct.pack('>HHHHi', 0, 0, 2, 2, 16))
            with self.assertRaisesRegex(RuntimeError, 'encoding 16'):
                smoke.check_pixels(client, 2, 2)

    def test_websocket_preserves_payload_in_same_packet_as_http_header(self):
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        errors = []
        def peer():
            try:
                connection, _ = listener.accept()
                with connection:
                    connection.settimeout(2)
                    header = bytearray()
                    while not header.endswith(b'\r\n\r\n'):
                        header.extend(smoke.recv_exact(connection, 1))
                    headers = dict(line.split(': ', 1) for line in header.decode().split('\r\n')[1:] if ': ' in line)
                    accept = base64.b64encode(hashlib.sha1((headers['Sec-WebSocket-Key']
                        + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').encode()).digest())
                    connection.sendall(b'HTTP/1.1 101 Switching Protocols\r\n'
                        + b'Upgrade: websocket\r\nConnection: Upgrade\r\n'
                        + b'Sec-WebSocket-Accept: ' + accept + b'\r\n\r\n'
                        + b'\x82\x0cRFB 003.008\n')
            except BaseException as error:
                errors.append(error)
            finally:
                listener.close()
        thread = threading.Thread(target=peer)
        thread.start()
        smoke.check_websocket(port=port)
        thread.join(3)
        if errors:
            raise errors[0]


if __name__ == '__main__':
    unittest.main(verbosity=2)
