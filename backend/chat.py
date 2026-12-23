import asyncio, json
import httpx2

BASE = "http://127.0.0.1:8000"
PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Chennai", "budget": 500}

async def main():
    async with httpx2.AsyncClient(timeout=120) as http:
        token = (await http.post(BASE + "/api/eval/token", json=PROFILE)).json()["token"]
        http.headers["Authorization"] = f"Bearer {token}"
        while (msg := input("\nYou: ")) != "exit":
            async with http.stream("POST", BASE + "/chat", json={"message": msg}) as r:
                async for line in r.aiter_lines():
                    if line:
                        print(json.loads(line))

asyncio.run(main())