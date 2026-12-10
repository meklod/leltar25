"""One-off image backfill: bounded batches, normal import and cache semantics."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "catalog-live.json"

def read_snapshot():
    return json.loads(OUT.read_text(encoding="utf-8"))

def progress(snapshot):
    rows = snapshot.get("items", [])
    found = sum(bool(r.get("image_url")) for r in rows)
    state = snapshot.get("shoe_lookup", {})
    return len(rows), found, state.get("month"), int(state.get("count", 0))

def main():
    deadline = time.monotonic() + 20 * 60
    previous = progress(read_snapshot())
    stagnant_batches = 0
    # A bulk pass is capped at six batches, not a monthly quota.
    for batch in range(1, 7):
        if time.monotonic() >= deadline:
            print("Backfill time safety boundary reached; normal scheduled sync remains active.", flush=True)
            break
        result = subprocess.run([sys.executable, str(ROOT / "scripts/sync_inventory.py")], cwd=ROOT)
        if result.returncode:
            if batch == 1:
                raise SystemExit(result.returncode)
            print("Later import failed; preserving last successful catalogue.", flush=True)
            break
        data = read_snapshot()
        total, found, month, used = progress(data)
        before_total, before_found, before_month, before_used = previous
        searches = used - before_used if month == before_month else used
        print(f"Backfill batch {batch}: {found}/{total} image references, {searches} searches.", flush=True)
        if total == found:
            print("All current items have an image reference.", flush=True)
            break
        if data.get("shoe_lookup", {}).get("result") in ("error", "cooldown") or data.get("product_lookup", {}).get("result") in ("error", "cooldown"):
            print("Provider error or cooldown: stopping rather than repeating failed requests.", flush=True)
            break
        if searches <= 0 and found <= before_found:
            print("No more currently eligible work; remaining rows need better identifiers or a later retry.", flush=True)
            break
        stagnant_batches = stagnant_batches + 1 if found <= before_found else 0
        if stagnant_batches >= 3:
            print("Three consecutive batches without new images; stopping bulk retries. Scheduled sync remains active.", flush=True)
            break
        previous = (total, found, month, used)
    data = read_snapshot()
    total, found, _, used = progress(data)
    print(f"Backfill result: {found}/{total} image references; {total-found} still missing; {used} monthly searches.", flush=True)

if __name__ == "__main__":
    main()
