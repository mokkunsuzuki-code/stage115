"""
Stage114 – Large file streaming transfer module (> 1MB)

QSP-114 ヘッダー付きで、256KB チャンクに分割して送信する。
"""

from pathlib import Path
import mimetypes
from typing import Dict, Any

from qsp_core.qsp_108_protocol import qsp108_encrypt, qsp108_decrypt
from transport.message_frame import build_header, send_frame, cipherdict_to_obj

CHUNK_SIZE = 256 * 1024  # 256KB


def send_large_file(sock, base_key: bytes, filepath: str) -> None:
    """
    大容量ファイル(>1MB)をチャンク分割して送信する。
    各チャンクごとに QSP-114 ヘッダーを付与する。
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"{path} が存在しません。")

    mime_type, _ = mimetypes.guess_type(str(path))
    if mime_type is None:
        mime_type = "application/octet-stream"

    size = path.stat().st_size
    print(f"[CLIENT] Sending large file in chunks: {path.name} ({size} bytes, mime={mime_type})")

    chunk_id = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break

            # チャンクごとのヘッダー
            header = build_header(
                payload_type="BIG",
                payload_length=len(chunk),
            )

            cipher_obj = qsp108_encrypt(
                base_key,
                chunk,
                role="client",
                purpose="stage114_file_big",
                extra_context={
                    "type": "FILE_BIG",
                    "filename": path.name,
                    "mime_type": mime_type,
                    "file_size": size,
                    "chunk_id": chunk_id,
                    "header_sequence": header["sequence"],
                },
            )

            import json
            payload: Dict[str, Any] = json.loads(cipher_obj.to_json())

            frame = {
                "header": header,
                "payload": payload,
            }
            # send_frame を使ってもよいが、frameを直接送信しても同じ
            send_frame(sock, header, payload)

            print(f"[CLIENT] Sent BIG chunk {chunk_id} ({len(chunk)} bytes, mime={mime_type})")
            chunk_id += 1

    print(f"[CLIENT] Finished sending large file: {path.name}, chunks={chunk_id}")


def handle_big_file_frame(base_key: bytes, frame: Dict[str, Any], recv_dir) -> None:
    """
    受信側：大容量ファイルのチャンクフレームを復号して、追記していく。
    """
    header = frame["header"]
    payload = frame["payload"]

    ad = payload["associated_data"]
    filename = ad.get("filename", "received_big.bin")
    mime_type = ad.get("mime_type", "application/octet-stream")
    chunk_id = ad.get("chunk_id", -1)

    cipher_obj = cipherdict_to_obj(payload)
    plaintext = qsp108_decrypt(base_key, cipher_obj)

    out_path = recv_dir / filename
    with open(out_path, "ab") as f:
        f.write(plaintext)

    print(
        f"[SERVER] Received BIG FILE chunk {chunk_id} "
        f"({len(plaintext)} bytes, mime={mime_type}), header.sequence={header.get('sequence')}"
    )
    print(f"[SERVER]   -> appended to: {out_path}")
