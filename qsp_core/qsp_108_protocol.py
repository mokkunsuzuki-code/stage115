"""
QSP-108: Quantum-Safe Protocol stage 108
========================================
「量子鍵（QKDで得られたとみなすキー）」を入力として、
AES-GCM を使って安全な暗号化・復号を行う “世界標準スタイル” のプロトコル。

ポイント:
- QKDキーをそのまま使わず HKDF でセッション鍵を導出（プライバシー増幅を内包）
- AES-256-GCM による認証付き暗号 (AEAD)
- プロトコルバージョン、ロール(Alice/Bob)、用途などを AAD に入れて改ざん検出

使い方(例):
    python qsp_108_protocol.py

"""

from __future__ import annotations

import base64
import json
import os
import time
import hmac
import hashlib
from dataclasses import dataclass, asdict
from typing import Any, Dict, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# =========================
# 設定・定数
# =========================

QSP108_VERSION = "QSP-108-v1"
HKDF_HASH = hashlib.sha256
AES_KEY_LEN = 32  # 256bit
NONCE_LEN = 12    # 96bit (AES-GCM 推奨)
MIN_QKD_KEY_LEN = 32  # 生のQKDキーの最小長（バイト）


# =========================
# ユーティリティ
# =========================

def b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64d(data_str: str) -> bytes:
    return base64.b64decode(data_str.encode("ascii"))


# =========================
# HKDF (SHA-256)
# =========================

def hkdf_extract(salt: bytes, ikm: bytes) -> bytes:
    """
    HKDF-Extract: PRK = HMAC(salt, IKM)
    """
    return hmac.new(salt, ikm, HKDF_HASH).digest()


def hkdf_expand(prk: bytes, info: bytes, length: int) -> bytes:
    """
    HKDF-Expand (RFC5869 相当の簡易実装)
    """
    hash_len = HKDF_HASH().digest_size
    if length <= 0 or length > 255 * hash_len:
        raise ValueError("HKDF length is too large")

    okm = b""
    t = b""
    counter = 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([counter]), HKDF_HASH).digest()
        okm += t
        counter += 1
    return okm[:length]


def hkdf_derive_aes_key(qkd_key: bytes, context_info: bytes) -> bytes:
    """
    QKDキー (生の鍵) から AES-256 鍵を HKDF で導出する。
    salt はゼロ固定でもよいが、ここでは「QSP-108 固有のsalt」を使う。
    """
    if len(qkd_key) < MIN_QKD_KEY_LEN:
        raise ValueError(f"QKD key too short, need >= {MIN_QKD_KEY_LEN} bytes")

    salt = b"QSP-108-HKDF-SALT"  # プロトコル固有の salt
    prk = hkdf_extract(salt, qkd_key)
    aes_key = hkdf_expand(prk, context_info, AES_KEY_LEN)
    return aes_key


# =========================
# データ構造
# =========================

@dataclass
class QSP108Ciphertext:
    """
    プロトコル QSP-108 で使う暗号データフォーマット。
    JSON でシリアライズできるようにシンプルな構造にしている。
    """
    version: str
    nonce: str           # base64 encoded
    ciphertext: str      # base64 encoded (AES-GCM 出力)
    associated_data: Dict[str, Any]

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)

    @staticmethod
    def from_json(data: str) -> "QSP108Ciphertext":
        obj = json.loads(data)
        return QSP108Ciphertext(
            version=obj["version"],
            nonce=obj["nonce"],
            ciphertext=obj["ciphertext"],
            associated_data=obj.get("associated_data", {}),
        )


# =========================
# プロトコル本体
# =========================

def qsp108_encrypt(
    qkd_key: bytes,
    plaintext: bytes,
    *,
    role: str = "alice",
    purpose: str = "message",
    extra_context: Optional[Dict[str, Any]] = None,
) -> QSP108Ciphertext:
    """
    QSP-108 で暗号化するメイン関数。

    - QKD鍵(qkd_key) から HKDF で AES鍵を導出
    - AES-256-GCM で暗号化
    - role / purpose / timestamp などを AAD に乗せて改ざんを検知
    """

    if extra_context is None:
        extra_context = {}

    # AAD に入れるメタ情報
    associated_data: Dict[str, Any] = {
        "protocol_version": QSP108_VERSION,
        "role": role,                 # "alice" or "bob" など
        "purpose": purpose,           # "message", "file", "session_key" など
        "timestamp": int(time.time()),
    }
    # ユーザー任意のメタ情報をマージ
    associated_data.update(extra_context)

    # AAD をバイト列にまとめる
    aad_bytes = json.dumps(associated_data, ensure_ascii=False, sort_keys=True).encode("utf-8")

    # QKD鍵から AES鍵を導出 (HKDF)
    context_info = b"QSP-108-AES-KEY" + aad_bytes
    aes_key = hkdf_derive_aes_key(qkd_key, context_info)

    # AES-GCM で暗号化
    aesgcm = AESGCM(aes_key)
    nonce = os.urandom(NONCE_LEN)
    ct = aesgcm.encrypt(nonce, plaintext, aad_bytes)

    return QSP108Ciphertext(
        version=QSP108_VERSION,
        nonce=b64e(nonce),
        ciphertext=b64e(ct),
        associated_data=associated_data,
    )


def qsp108_decrypt(
    qkd_key: bytes,
    cipher_obj: QSP108Ciphertext,
) -> bytes:
    """
    QSP-108 で復号するメイン関数。

    - 受け取った associated_data を AAD としてそのまま使う
    - 同じ QKD鍵から同じHKDF処理を行い AES鍵を再現
    - AES-GCM で復号。AAD/タグチェックが通らなければ例外。
    """
    if cipher_obj.version != QSP108_VERSION:
        raise ValueError(f"Unsupported protocol version: {cipher_obj.version}")

    # AAD をバイト列にまとめ直す
    aad_bytes = json.dumps(cipher_obj.associated_data, ensure_ascii=False, sort_keys=True).encode("utf-8")

    # QKD鍵から AES鍵を復元
    context_info = b"QSP-108-AES-KEY" + aad_bytes
    aes_key = hkdf_derive_aes_key(qkd_key, context_info)

    # 復号
    aesgcm = AESGCM(aes_key)
    nonce = b64d(cipher_obj.nonce)
    ciphertext = b64d(cipher_obj.ciphertext)

    plaintext = aesgcm.decrypt(nonce, ciphertext, aad_bytes)
    return plaintext


# =========================
# QKDキーの「疑似生成」(デモ用)
# =========================

def simulate_qkd_key(length: int = 64) -> bytes:
    """
    本物のQKD装置の代わりに、QKDで共有されたとみなす
    乱数キーを擬似的に生成する関数。
    実機ではここが「量子チャネル＋古典チャネル」で置き換わる。
    """
    if length < MIN_QKD_KEY_LEN:
        raise ValueError(f"QKD key length must be >= {MIN_QKD_KEY_LEN}")
    return os.urandom(length)


# =========================
# デモ用 main
# =========================

def demo():
    print(f"[QSP-108 Demo] version = {QSP108_VERSION}")

    # 1. QKDで共有されたとみなす鍵を生成（AliceとBobは同じ鍵を持つ）
    qkd_shared_key = simulate_qkd_key(64)
    print(f"QKD共有鍵 (len={len(qkd_shared_key)}bytes) を生成しました。")

    # 2. Alice がメッセージを暗号化
    message = "これは QSP-108 プロトコルによる暗号メッセージのテストです。"
    plaintext = message.encode("utf-8")

    print("\n[ALICE] 平文メッセージ:", message)

    cipher_obj = qsp108_encrypt(
        qkd_key=qkd_shared_key,
        plaintext=plaintext,
        role="alice",
        purpose="demo_message",
        extra_context={
            "sender": "Alice",
            "receiver": "Bob",
            "note": "Stage108 demo",
        },
    )

    print("\n[ALICE] 暗号データ(JSON):")
    print(cipher_obj.to_json())

    # 3. Bob 側で復号
    print("\n[BOB] 受信した暗号データを復号中…")
    recovered_plain = qsp108_decrypt(qkd_key=qkd_shared_key, cipher_obj=cipher_obj)
    recovered_message = recovered_plain.decode("utf-8")

    print("[BOB] 復号結果:", recovered_message)

    # 4. 成功チェック
    if recovered_message == message:
        print("\n✅ 復号成功: 元のメッセージと一致しました。")
    else:
        print("\n❌ 復号失敗: 元のメッセージと一致しません。")


if __name__ == "__main__":
    demo()
