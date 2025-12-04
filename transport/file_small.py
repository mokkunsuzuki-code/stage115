"""
Stage114 – Small file transfer module (<= 1MB)

QSP-114 ヘッダー付きの小容量ファイル転送。
"""

from pathlib import Path
import mimetypes
from typing import Dict, Any

from qsp_core.qsp_108_protocol import qsp108_encrypt, qsp108_decrypt
from transport.message_frame import build_header, send_frame, cipherdict_to_obj


def send_small_file(sock, base_key: bytes, filepath: str) -> None:
    """
    小容量ファイル(<=1MB)を 1フレームで送信する。
    ヘッダーは QSP-114 形式。
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"{path} が存在しません。")

    mime_type, _ = mimetypes.guess_type(str(path))
    if mime_type is None:
        mime_type = "application/octet-stream"

    data = path.read_bytes()
    size = len(data)

    # ヘッダー作成（FILE タイプ）
    header = build_header(payload_type="FILE", payload_length=size)

    # 暗号化（ヘッダー情報も extra_context に入れておく）
    cipher_obj = qsp108_encrypt(
        base_key,
        data,
        role="client",
        purpose="stage114_file_small",
        extra_context={
            "type": "FILE_SMALL",
            "filename": path.name,
            "mime_type": mime_type,
            "file_size": size,
            "header_sequence": header["sequence"],
        },
    )

    import json
    payload: Dict[str, Any] = json.loads(cipher_obj.to_json())

    # ヘッダー＋ペイロードを1フレームとして送信
    send_frame(sock, header, payload)
    print(f"[CLIENT] Sent small file: {path.name} ({size} bytes, mime={mime_type})")


def handle_small_file_frame(base_key: bytes, frame: Dict[str, Any], recv_dir) -> None:
    """
    受信側：小容量ファイルフレームを復号して保存する。
    """
    header = frame["header"]
    payload = frame["payload"]

    filename = payload["associated_data"].get("filename", "received_small.bin")
    mime_type = payload["associated_data"].get("mime_type", "application/octet-stream")

    cipher_obj = cipherdict_to_obj(payload)
    plaintext = qsp108_decrypt(base_key, cipher_obj)

    out_path = recv_dir / filename
    out_path.write_bytes(plaintext)

    print(f"[SERVER] Received SMALL FILE: {filename} ({len(plaintext)} bytes, mime={mime_type})")
    print(f"[SERVER]   -> saved to: {out_path}")
    print(f"[SERVER]   header.sequence = {header.get('sequence')}, payload_length = {header.get('payload_length')}")
