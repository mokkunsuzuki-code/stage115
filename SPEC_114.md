# QSP-114 Formal Protocol Header Specification

## 1. Overview
QSP-114 は、QSP-108 暗号コアを基盤として構築される  
**正式なプロトコルヘッダー仕様**である。

本仕様の目的：
- 通信を「プロトコル」として標準化する
- データの種類・サイズ・順序を正確に扱う
- バージョン管理を可能にする
- 将来の QKD 鍵交換・再送制御・API高速化に対応する

---

## 2. Header Format

すべてのフレームは「ヘッダー + ペイロード」で構成される。

```
+------------------+
| QSP Header       |  ← 暗号化しない（AADに含める）
+------------------+
| Encrypted Payload | ← AES-256-GCMで暗号化
+------------------+
```

---

## 3. QSP-114 Header Definition

```jsonc
{
  "protocol_version": "QSP-114",
  "cipher": "QSP-108-AES256GCM",
  "session_id": 1001,
  "sequence": 45,
  "timestamp": 1735920000,
  "payload_type": "MSG | FILE | BIG | CONTROL",
  "payload_length": 102400
}
```

### 3.1 フィールド説明

| 名前 | 説明 |
|------|------|
| protocol_version | プロトコルのバージョン（今回は QSP-114） |
| cipher | 暗号スイート名 |
| session_id | クライアント・サーバ通信ごとの一意ID |
| sequence | フレームの連番 |
| timestamp | UNIX時刻 |
| payload_type | MSG / FILE / BIG / CONTROL |
| payload_length | 平文の長さ（整合性確認用） |

---

## 4. Security Model: AAD

QSP-114 ではヘッダーを暗号化しないが、  
**AES-GCMの AAD（追加認証データ）として完全保護**する。

これにより：

- ヘッダーが改ざんされれば復号に失敗する  
- 悪意ある攻撃者が payload_type や sequence を書き換えられない  
- プロトコルの整合性が保証される

---

## 5. Payload Types (QSP-114)

| 種類 | 用途 |
|------|------|
| MSG | テキストメッセージ |
| FILE | 小容量ファイル（<=1MB） |
| BIG | 大容量ファイル（チャンク分割方式） |
| CONTROL | 心拍確認、再送要求など（将来的に使用） |

---

## 6. Sequence Handling

大容量ファイルのチャンクは：

```
BIG chunk 0
BIG chunk 1
BIG chunk 2
...
```

とシーケンス番号で順序保証する。

---

## 7. Backward Compatibility

- QSP-113（前バージョン）とは構造が異なるため互換性は持たない  
- 今後の QSP-115/116 ではヘッダ部分の互換性を維持する

---

## 8. Use Cases

- 量子安全なファイル送信システム  
- QKDネットワーク統合  
- 国際標準化プロトコルに向けた前段階  
- セキュアメッセージングアプリ  
- IoTデバイス通信の暗号化 