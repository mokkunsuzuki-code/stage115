import asyncio
import os
import time
from transport.message_frame import QSPFrame


class QSPClientAsync:
    """QSP-114 ヘッダ付きの非同期クライアント"""

    def __init__(self):
        self.reader = None
        self.writer = None
        self.session_id = int(time.time())
        self.sequence = 0
        self.receive_callback = None  # 必要なら外からコールバック登録可

    async def connect(self, host: str = "127.0.0.1", port: int = 5000):
        """サーバへ接続し、受信ループをバックグラウンドで開始"""
        print("[Client] Connecting...")
        self.reader, self.writer = await asyncio.open_connection(host, port)
        print("[Client] Connected!")

        # 受信ループを別タスクで動かす
        asyncio.create_task(self.receive_loop())

    # -----------------------------
    # テキスト送信
    # -----------------------------
    async def send_text(self, message: str):
        payload = message.encode("utf-8")
        header = self._make_header("MSG", len(payload))
        frame = QSPFrame.build(header, payload)

        self.writer.write(frame)
        await self.writer.drain()
        print("[Client] Sent text")
        self.sequence += 1

    # -----------------------------
    # ファイル送信（小/大を自動判定）
    # -----------------------------
    async def send_file(self, filename: str):
        filesize = os.path.getsize(filename)

        if filesize <= 1 * 1024 * 1024:  # 1MB 以下 → FILE
            print(f"[Client] Sending small file: {filename}")
            with open(filename, "rb") as f:
                payload = f.read()

            header = self._make_header("FILE", len(payload))
            frame = QSPFrame.build(header, payload)

            self.writer.write(frame)
            await self.writer.drain()
            print("[Client] Sent small file")
            self.sequence += 1
        else:
            print(f"[Client] Sending BIG file: {filename}")
            await self.send_big_file(filename)

    # -----------------------------
    # 大容量ファイル（チャンク送信）
    # -----------------------------
    async def send_big_file(self, filename: str):
        CHUNK = 256 * 1024  # 256KB
        index = 0

        with open(filename, "rb") as f:
            while True:
                chunk = f.read(CHUNK)
                if not chunk:
                    break

                header = self._make_header("BIG", len(chunk))
                frame = QSPFrame.build(header, chunk)

                self.writer.write(frame)
                await self.writer.drain()

                print(f"[Client] Sent BIG chunk {index}")
                index += 1
                self.sequence += 1

        print("[Client] BIG file send complete")

    # -----------------------------
    # 受信ループ（常時受信）
    # -----------------------------
    async def receive_loop(self):
        print("[Client] Receive loop started")
        while True:
            try:
                raw = await self.reader.read(4096000)
                if not raw:
                    # 接続が切れた場合など
                    await asyncio.sleep(0.1)
                    continue

                header, plaintext = QSPFrame.parse_and_decrypt(raw)
                ptype = header["payload_type"]
                size = header["payload_length"]

                print(f"[Client] Received frame: type={ptype}, size={size}")

                if self.receive_callback is not None:
                    # コールバックが async でも sync でも動くように工夫
                    result = self.receive_callback(header, plaintext)
                    if asyncio.iscoroutine(result):
                        await result

            except Exception as e:
                print("[Client] Receive error:", e)
                break

    # -----------------------------
    # 内部：ヘッダ生成
    # -----------------------------
    def _make_header(self, ptype: str, length: int) -> dict:
        return {
            "protocol_version": "QSP-114",
            "cipher": "QSP-108-AES256GCM",
            "session_id": self.session_id,
            "sequence": self.sequence,
            "timestamp": int(time.time()),
            "payload_type": ptype,
            "payload_length": length,
        }
