import asyncio
import json
import os
import time
from qsp_core.qsp_108_protocol import QSP108
from transport.message_frame import QSPFrame


class QSPServerAsync:
    def __init__(self, host="127.0.0.1", port=5000):
        self.host = host
        self.port = port
        self.crypto = QSP108()

    async def start(self):
        server = await asyncio.start_server(self.handle_client, self.host, self.port)
        print(f"[Server] Running on {self.host}:{self.port}")

        async with server:
            await server.serve_forever()

    # -----------------------
    # CLIENT HANDLER
    # -----------------------
    async def handle_client(self, reader, writer):
        addr = writer.get_extra_info("peername")
        print(f"[Server] Client connected: {addr}")

        while True:
            try:
                raw = await reader.read(4096000)
                if not raw:
                    continue

                header, payload = QSPFrame.parse_and_decrypt(raw, self.crypto)
                ptype = header["payload_type"]

                print(f"[Server] Received: type={ptype} size={header['payload_length']} seq={header['sequence']}")

                # ファイル保存処理
                if ptype in ["FILE", "BIG"]:
                    self._save_file(header, payload)

            except Exception as e:
                print("[Server] Error:", e)
                break

    # -----------------------
    # FILE RECONSTRUCTION
    # -----------------------
    def _save_file(self, header, payload):
        session = header["session_id"]
        seq = header["sequence"]
        ptype = header["payload_type"]

        folder = f"received_{session}"
        os.makedirs(folder, exist_ok=True)

        # BIG → 分割ファイル
        if ptype == "BIG":
            with open(f"{folder}/chunk_{seq}.bin", "wb") as f:
                f.write(payload)
            return

        # FILE → 単体保存
        with open(f"{folder}/file.bin", "wb") as f:
            f.write(payload)
        print(f"[Server] Saved FILE → {folder}/file.bin")
