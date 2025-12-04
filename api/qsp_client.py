import asyncio
import json
import time
import os
from qsp_core.qsp_108_protocol import QSP108
from transport.message_frame import QSPFrame


class QSPClientAsync:
    def __init__(self):
        self.reader = None
        self.writer = None
        self.session_id = int(time.time())
        self.sequence = 0
        self.crypto = QSP108()  # AES-256-GCM
        self.receive_callback = None  # 任意のコールバックを登録できる

    async def connect(self, host="127.0.0.1", port=5000):
        print("[Client] Connecting...")
        self.reader, self.writer = await asyncio.open_connection(host, port)
        print("[Client] Connected!")

        # 受信ループ開始（並列で動く）
        asyncio.create_task(self.receive_loop())

    # -----------------------
    # TEXT SEND
    # -----------------------
    async def send_text(self, message: str):
        payload = message.encode()
        header = self._make_header("MSG", len(payload))
        frame = QSPFrame.build(header, payload, self.crypto)

        self.writer.write(frame)
        await self.writer.drain()
        self.sequence += 1
        print("[Client] Sent text")

    # -----------------------
    # SMALL FILE
    # -----------------------
    async def send_file(self, filename):
        filesize = os.path.getsize(filename)

        if filesize <= 1 * 1024 * 1024:  # 1MB以下 → FILE
            print("[Client] Sending small file...")
            payload = open(filename, "rb").read()

            header = self._make_header("FILE", len(payload))
            frame = QSPFrame.build(header, payload, self.crypto)

            self.writer.write(frame)
            await self.writer.drain()
            self.sequence += 1

        else:
            print("[Client] Sending BIG file in chunks...")
            await self.send_big_file(filename)

    # -----------------------
    # BIG FILE (チャンク方式)
    # -----------------------
    async def send_big_file(self, filename):
        CHUNK = 256 * 1024
        f = open(filename, "rb")
        index = 0

        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break

            header = self._make_header("BIG", len(chunk))
            frame = QSPFrame.build(header, chunk, self.crypto)

            self.writer.write(frame)
            await self.writer.drain()

            print(f"[Client] Sent BIG chunk {index}")
            index += 1
            self.sequence += 1

        f.close()
        print("[Client] BIG file send complete")

    # -----------------------
    # RECEIVE LOOP（常時受信）
    # -----------------------
    async def receive_loop(self):
        print("[Client] Receive loop started")

        while True:
            try:
                raw = await self.reader.read(4096000)
                if not raw:
                    continue

                header, payload = QSPFrame.parse_and_decrypt(raw, self.crypto)

                print(f"[Client] Received: type={header['payload_type']} size={header['payload_length']}")

                # コールバックが登録されていれば通知
                if self.receive_callback:
                    await self.receive_callback(header, payload)

            except Exception as e:
                print("[Client] Receive error:", e)
                break

    # -----------------------
    # INTERNAL: HEADER BUILDER
    # -----------------------
    def _make_header(self, ptype, length):
        return {
            "protocol_version": "QSP-114",
            "cipher": "QSP-108-AES256GCM",
            "session_id": self.session_id,
            "sequence": self.sequence,
            "timestamp": int(time.time()),
            "payload_type": ptype,
            "payload_length": length
        }
