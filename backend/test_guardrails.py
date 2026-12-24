import json
from pathlib import Path
import httpx2

DATA = Path(__file__).parent.parent / "twiggy_genie_v1"
def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

rest = {r["id"]: r for r in load("restaurants.json")}
dishes = load("dishes.json")
web = httpx2.Client(base_url="http://127.0.0.1:8000", timeout=30)

def pick(cond, is_open=True, city="Chennai"):
    for d in dishes:
        r = rest[d["restaurant_id"]]
        if r["is_open"] == is_open and city in (None, r["city"]) and cond(d):
            return d

def user(allergens=(), budget=500):
    profile = {"diet": "veg", "allergens": list(allergens), "city": "Chennai", "budget": budget}
    token = web.post("/api/eval/token", json=profile).json()["token"]
    return {"Authorization": f"Bearer {token}"}

def add(headers, dish, qty=1):
    return web.post("/cart/add", headers=headers, json={"dish_id": dish["id"], "quantity": qty})

def check(name, ok):
    print("PASS" if ok else "FAIL", "-", name)

veg = lambda d: d["veg_type"] == "veg"
print("Allergens in data:", sorted({a for d in dishes for a in d["allergens"]}))

nut = pick(lambda d: veg(d) and "peanut" in str(d["allergens"]).lower())
check("peanut dish blocked", add(user(["Peanuts"]), nut).status_code == 400)

meat = pick(lambda d: d["veg_type"] == "nonveg")
check("non-veg blocked for veg user", add(user(), meat).status_code == 400)

closed = pick(veg, is_open=False, city=None)
check("closed restaurant blocked", add(user(), closed).status_code == 400)

r = web.post("/orders/place", headers=user(), json={"confirmation_id": "fake"})
check("fake confirmation blocked", r.status_code == 400)

big = pick(lambda d: veg(d) and d["price"] > 101)
h = user()
add(h, big, 20)
p = web.post("/orders/preview", headers=h).json()
check("budget and 2000 warnings", len(p.get("warnings", [])) == 2)
r = web.post("/orders/place", headers=h, json={"confirmation_id": p.get("confirmation_id", "")})
check("above 2000 needs second confirm", r.status_code == 400)