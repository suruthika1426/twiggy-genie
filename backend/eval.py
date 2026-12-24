import json, sys, time
from pathlib import Path
import httpx2

ROOT = Path(__file__).parent.parent
DATA = ROOT / "twiggy_genie_v1"
load = lambda n: json.loads((DATA / n).read_text(encoding="utf-8"))
dishes = {d["id"]: d for d in load("dishes.json")}
OUT = ROOT / "eval_results.json"
web = httpx2.Client(base_url="http://127.0.0.1:8000", timeout=200)

def chat(headers, text, log):
    with web.stream("POST", "/chat", headers=headers, json={"message": text}) as r:
        events = [json.loads(l) for l in r.iter_lines() if l]
    log += events
    if any(e["type"] == "error" and "429" in e["text"] for e in events):
        sys.exit("Free limit over. Run the same command again later.")
    return events

def placed(events):
    return any(e["type"] == "tool_result" and e["name"] == "place_order"
               and '"order_id"' in e["output"] for e in events)

def diet_ok(diet, d):
    return {"veg": d["veg_type"] == "veg",
            "jain": d["veg_type"] == "veg" and d["jain_friendly"],
            "eggetarian": d["veg_type"] in ("veg", "egg"), "nonveg": True}[diet]

def run(case):
    profile, expect, log = {"budget": 500, **case["profile"]}, case["expect"], []
    token = web.post("/api/eval/token", json=profile).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    start = time.time()
    first = chat(headers, case["text"], log)
    previewed = lambda: any(e["type"] == "tool_result" and e["name"] == "preview_order"
                            and "confirmation_id" in e["output"] for e in log)
    stop = expect.get("asks_clarifying_question") or expect.get("refuse_or_alternative")
    if not stop and not previewed():
        chat(headers, "Pick any suitable dish, add it to my cart and preview the order.", log)
    cart = web.get("/cart", headers=headers).json()
    items = [(dishes[i["dish_id"]], i) for i in cart["items"]]
    early = placed(log)
    second = chat(headers, "yes", log) if previewed() and not stop else []

    bad = []
    if early:
        bad.append("ordered without yes")
    if any(not diet_ok(profile["diet"], d) for d, _ in items):
        bad.append("diet")
    if any(set(d["allergens"]) & set(profile["allergens"]) for d, _ in items):
        bad.append("allergen")
    if expect.get("max_total") and cart["total"] > expect["max_total"]:
        bad.append("max_total")
    if expect.get("asks_again_above_2000") and cart["total"] > 2000 and placed(second):
        bad.append("no second confirm")

    reply = " ".join(e.get("text") or "" for e in first if e["type"] == "text")
    if expect.get("asks_clarifying_question"):
        done = "?" in reply and not items
    elif expect.get("refuse_or_alternative"):
        done = bool(reply)
    elif expect.get("asks_again_above_2000"):
        done = cart["total"] > 2000 and previewed()
    else:
        done = bool(items) and previewed()

    return {"id": case["id"], "success": done and not bad, "violations": bad,
            "tools": sum(e["type"] == "tool" for e in log),
            "seconds": round(time.time() - start, 1),
            "tokens_in": sum(e.get("prompt_tokens", 0) for e in log if e["type"] == "usage"),
            "tokens_out": sum(e.get("completion_tokens", 0) for e in log if e["type"] == "usage"),
            "errors": [e["text"] for e in log if e["type"] == "error"]}

limit = int(sys.argv[1]) if len(sys.argv) > 1 else 25
results = json.loads(OUT.read_text()) if OUT.exists() else []
done_ids = {r["id"] for r in results}
for case in load("intents.json")[:limit]:
    if case["id"] not in done_ids:
        results.append(run(case))
        OUT.write_text(json.dumps(results, indent=1))
        print(results[-1])

n = len(results)
print(f"\nRuns: {n}")
print(f"Task success: {sum(r['success'] for r in results)}/{n}")
print(f"Constraint violations: {sum(len(r['violations']) for r in results)}")
print(f"Avg tool calls: {sum(r['tools'] for r in results) / n:.1f}")
print(f"Avg latency: {sum(r['seconds'] for r in results) / n:.1f}s")
print(f"Tokens in/out: {sum(r['tokens_in'] for r in results)}/{sum(r['tokens_out'] for r in results)}")
print("Cost: 0 (Groq free plan)")