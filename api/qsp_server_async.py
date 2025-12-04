import asyncio
import os
from transport.message_frame import QSPFrame


class QSPServerAsync:
    """QSP-114 ヘッダ付きの非同期サーバ"""

    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        self.host = host
        self.port = port

    async def start(self):
        """サーバ起動"""
        server = await asyncio.start_server(self.handle_client, self.host, self.port)
        print(f"[Server] Running on {self.host}:{self.port}")

        async with server:
            await server.serve_forever()

    # -----------------------------
    # クライアントごとのハンドラ
    # -----------------------------
    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        addr = writer.get_extra_info("peername")
        print(f"[Server] Client connected: {addr}")

        while True:
            try:
                raw = await reader.read(4096000)
                if not raw:
                    await asyncio.sleep(0.1)
                    continue

                header, plaintext = QSPFrame.parse_and_decrypt(raw)
                ptype = header["payload_type"]
                size = header["payload_length"]
                seq = header["sequence"]

                print(f"[Server] Received: type={ptype}, size={size}, seq={seq}")

                if ptype == "MSG":
                    self._handle_text(header, plaintext)
                elif ptype in ("FILE", "BIG"):
                    self._handle_file(header, plaintext)
                else:
                    print(f"[Server] Unknown payload_type: {ptype}")

            except Exception as e:
                print("[Server] Error:", e)
                break

        writer.close()
        await writer.wait_closed()
        print(f"[Server] Client disconnected: {addr}")

    # -----------------------------
    # テキスト処理
    # -----------------------------
    def _handle_text(self, header: dict, plaintext: bytes):
        try:
            text = plaintext.decode("utf-8")
        except UnicodeDecodeError:
            text = str(plaintext)
        print(f"[Server] TEXT from client: {text}")

    # -----------------------------
    # ファイル処理
    # -----------------------------
    def _handle_file(self, header: dict, chunk: bytes):
        session = header["session_id"]
        seq = header["sequence"]
        ptype = header["payload_type"]

        folder = f"received_{session}"
        os.makedirs(folder, exist_ok=True)

        if ptype == "FILE":
            # 単発ファイル
            out_path = os.path.join(folder, "file.bin")
            with open(out_path, "wb") as f:
                f.write(chunk)
            print(f"[Server] Saved FILE → {out_path}")
        else:
            # BIG（チャンク分割）: chunk_<seq>.bin として保存
            out_path = os.path.join(folder, f"chunk_{seq}.bin")
            with open(out_path, "wb") as f:
                f.write(chunk)
            print(f"[Server] Saved BIG chunk → {out_path}")
