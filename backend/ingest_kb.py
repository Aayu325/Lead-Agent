import asyncio
from db import db
from rag import ingest


async def main():
    n = await ingest(db)
    print(f"{n} chunks save ya update ho gaye")


asyncio.run(main())