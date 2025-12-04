import asyncio
from api.qsp_server_async import QSPServerAsync

async def main():
    server = QSPServerAsync(host="127.0.0.1", port=5000)
    await server.start()

if __name__ == "__main__":
    asyncio.run(main())
