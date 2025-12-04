import asyncio
from api.qsp_client_async import QSPClientAsync

async def main():
    client = QSPClientAsync()
    await client.connect("127.0.0.1", 5000)

    # テキスト送信
    await client.send_text("こんにちは！これはStage115のasyncテストです。")

    # 小さいテキストファイル送信
    await client.send_file("sample_message.txt")

    # （必要なら大容量ファイルもテスト）
    # await client.send_file("big_test.bin")

    await asyncio.sleep(3)

if __name__ == "__main__":
    asyncio.run(main())
