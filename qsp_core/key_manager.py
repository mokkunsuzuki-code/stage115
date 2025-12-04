"""
Key Manager for Stage113

将来は:
    - 実際のQKD装置から鍵を取得
    - セッションごとの鍵ローテーション
などに拡張できるようにしておく。

今はデモ用の固定キーを返すだけ。
"""

DEMO_QKD_KEY = b"QSP-108-DEMO-KEY-" * 4  # 64bytes + α


def get_demo_qkd_key() -> bytes:
    return DEMO_QKD_KEY
