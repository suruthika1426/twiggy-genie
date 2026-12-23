import asyncio
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

BASE = "http://127.0.0.1:8000"
PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Chennai", "budget": 500}

async def main():
    async with httpx2.AsyncClient() as web:
        token = (await web.post(BASE + "/api/eval/token", json=PROFILE)).json()["token"]

    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers) as http:
        async with Client(streamable_http_client(BASE + "/mcp", http_client=http)) as client:
            tools = await client.list_tools()
            print("TOOLS:", [t.name for t in tools.tools])

            async def call(name, args=None):
                result = await client.call_tool(name, args or {})
                print("\n" + name, "->", result.structured_content or result.content)
                return result.structured_content

            await call("add_to_cart", {"dish_id": "D0127", "quantity": 1})
            preview = await call("preview_order")
            await call("place_order", {"confirmation_id": "fake"})
            await call("place_order", {"confirmation_id": preview["confirmation_id"]})

asyncio.run(main())

