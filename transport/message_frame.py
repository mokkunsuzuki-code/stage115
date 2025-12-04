import json
from typing import Dict, Tuple

from qsp_core.qsp_108_protocol import (
    QSP108Ciphertext,
    qsp108_encrypt,
    qsp108_decrypt,
)

# 32バイト以上のデモ用 QKD 鍵
DEMO_QKD_KEY = b"QKD-DEMO-KEY-32-BYTES-LONG-STRING!!"


class QSPFrame:
    """
    QSP-114 フレームを表現するユーティリティクラス。

    フレーム構造（JSON）:
    {
        "header": { ... QSP-114 header ... },
        "ciphertext": { ... QSP108Ciphertext.to_json() ... }
    }
    """

    @staticmethod
    def build(header: Dict, payload: bytes) -> bytes:
        """
        ヘッダー + ペイロード(平文) から、
        QSP108 で暗号化されたフレームを生成して bytes で返す。

        ※ 現段階では qsp_108_protocol が AAD 未対応のため、
           ヘッダーは「構造として分離」するのみ。
        """
        # ★ 引数は「鍵 ＋ 平文」の 2つだけにする
        cipher_obj: QSP108Ciphertext = qsp108_encrypt(DEMO_QKD_KEY, payload)

        frame = {
            "header": header,
            "ciphertext": cipher_obj.to_json(),
        }

        # 送信用に JSON → bytes
        return json.dumps(frame, separators=(",", ":")).encode("utf-8")

    @staticmethod
    def parse_and_decrypt(raw: bytes) -> Tuple[Dict, bytes]:
        """
        受信した bytes からフレームを復号し、
        (header, plaintext) を返す。
        """
        # JSON デコード
        obj = json.loads(raw.decode("utf-8"))

        header = obj["header"]
        cipher_json = obj["ciphertext"]

        cipher_obj = QSP108Ciphertext.from_json(cipher_json)
        plaintext: bytes = qsp108_decrypt(DEMO_QKD_KEY, cipher_obj)

        return header, plaintext
