# QSP-115 – Asynchronous API Layer Specification  
**Quantum-Safe Protocol (QSP) – Async Application Layer**

---

## 1. Overview
QSP-115 は、QSP-114（正式プロトコルヘッダ仕様）の上に構築される  
**非同期・高機能 API レイヤー**である。

目的：
- 大容量通信を高速化
- 送信と受信を同時に処理
- API を「1行で扱える」レベルまで簡易化
- 実用アプリケーションに必要な使い勝手を提供
- プロトコル仕様（QSP-114）との完全統合

QSP-115 は “実装” ではなく “設計＋フレームワーク化” を目的とする。

---

## 2. Architecture

```
+-----------------------------+
| Application (User Code)     |
+-------------+---------------+
| QSP-API (Async Layer)       |
| - QSPClientAsync            |
| - QSPServerAsync            |
+-------------+---------------+
| QSP-114 Protocol (Header)   |
+-------------+---------------+
| Transport Layer (TCP)       |
+-----------------------------+
```

---

## 3. Features

### 3.1 非同期通信（asyncio）
QSP-115 では全APIが非同期関数となる。

- `async def connect()`
- `async def send_text()`
- `async def send_file()`
- `async def receive_loop()`

### 3.2 バックグラウンド受信（receive_loop）
アプリが何もしていなくても受信を自動的に続ける。

### 3.3 並列送受信
送信しながら、同時に相手からのデータを受信可能。

### 3.4 QSP-114 ヘッダの完全統合
送受信すべてのフレームが以下構造：

```
HEADER (plaintext + AAD)
PAYLOAD (AES-256-GCM encrypted)
```

### 3.5 例外処理＋エラー制御
- 接続失敗
- タイムアウト
- チャンク欠落
- ヘッダ改ざん
- プロトコルバージョン不一致

---

## 4. API Specification

### 4.1 Client API

#### 4.1.1 connect()
```
await client.connect(host, port)
```
- サーバーとTCP接続
- セッションID生成
- シーケンス番号初期化

#### 4.1.2 send_text()
```
await client.send_text("こんにちは")
```
- payload_type="MSG"
- 自動でQSP-114ヘッダ付与

#### 4.1.3 send_file()
```
await client.send_file("image.png")
```
- 1MB以下は FILE
- 1MB以上は BIG（チャンク分割）
- チャンクは sequence により順序制御

#### 4.1.4 receive_loop()
```
asyncio.create_task(client.receive_loop())
```
- 常時受信
- ペイロード種別に応じて自動処理

---

### 4.2 Server API

#### 4.2.1 start()
```
await server.start(host, port)
```

#### 4.2.2 handle_client()
サーバーはクライアントごとに非同期タスクを割り当てる。

---

## 5. Header Integration (QSP-114)

送信フレーム共通仕様：

```
{
  "header": {
    "protocol_version": "QSP-114",
    "cipher": "QSP-108-AES256GCM",
    "session_id": int,
    "sequence": int,
    "timestamp": epoch,
    "payload_type": "MSG|FILE|BIG",
    "payload_length": int
  },
  "payload": "<encrypted bytes>"
}
```

ヘッダは GCM の AAD として扱い、改ざんすれば復号失敗。

---

## 6. File Transfer Specification

### 6.1 Small File: FILE
- payload_length ≤ 1MB
- 1フレームで送信

### 6.2 Large File: BIG（チャンク方式）
- payload_length > 1MB
- 256KB チャンクに分割
- sequence によって順序保証
- 受信側は自動で再構築

---

## 7. Error Model

| エラー | 説明 | 対応 |
|-------|------|------|
| VERSION_MISMATCH | プロトコル不一致 | 通信終了 |
| HEADER_TAMPERED | AAD改ざん | 復号失敗 |
| CHUNK_LOST | チャンク欠落 | 再送実装予定 |
| FILE_TOO_LARGE | サイズ制限超過 | エラー返却 |
| TIMEOUT | 接続 or 読み取り遅延 | リトライ |

---

## 8. Compatibility

| バージョン | 互換性 |
|------------|--------|
| QSP-113 | 非互換（構造が違う） |
| QSP-114 | 完全互換 |
| QSP-115 | API層のみ追加、プロトコルはQSP-114のまま |

---

## 9. Use Cases

- 安全なメッセージアプリ  
- 大容量ファイル転送サービス  
- IoT機器のセキュア通信  
- QKDネットワークとの統合  
- 自動同期機能を持つクライアントアプリ  

---

## 10. Future Extensions (QSP-116+)

- 再送制御（Reliable Transport）
- セッション鍵ローテーション
- QKD鍵への自動切り替え
- マルチストリーム化（QUIC型）
- 圧縮付きフレーム

---

## 11. LICENSE
MIT License © 2025 Motohiro Suzuki