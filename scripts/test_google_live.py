"""Isolated real Google Sheets integration check. Never writes production data."""
import datetime as dt
import functools
import http.server
import json
import os
import shutil
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import sync_inventory as inv

ROOT=Path(__file__).resolve().parents[1]
TEST=ROOT/"inventory-test"
LIVE=ROOT/"catalog-live.json"
SOURCE="https://docs.google.com/spreadsheets/d/1lQG4OvhEjyJBN-aHjy_gA26at8Ojomw_MX5ebvNV_ZM/export?format=xlsx"
TV="Samsung 55 CU7172 – TESZT LELTÁR25"
SKU="DD1391-100"

def main():
    before=LIVE.read_bytes()
    baseline=json.loads((TEST/"baseline.json").read_text(encoding="utf-8"))
    previous=json.loads((TEST/"catalog-live.json").read_text(encoding="utf-8"))
    status=json.loads((TEST/"sync-status.json").read_text(encoding="utf-8"))
    event=os.environ.get("GITHUB_EVENT_NAME","local")
    external=event=="workflow_dispatch" and os.environ.get("TRIGGER_SOURCE")=="cron-job.org"
    automatic=event=="schedule" or external
    # Use the exact production importer and lookup code, but only the test workbook and path.
    inv.SOURCE=SOURCE
    inv.OUT=TEST/"catalog-live.json"
    assert inv.OUT.resolve()!=LIVE.resolve()
    inv.main()
    snap=json.loads(inv.OUT.read_text(encoding="utf-8"))
    rows=snap["items"]
    tv=[r for r in rows if r["model"]==TV]
    shoe=[r for r in rows if r["cat"]=="Cipők" and r["title"]==SKU]
    checks=[]
    def check(label,condition):
        assert condition,label
        checks.append(label);print("PASS: "+label,flush=True)
    check("Production JSON unchanged",LIVE.read_bytes()==before)
    check("Source is isolated Google workbook",inv.SOURCE==SOURCE and "1BNSH5Syg" not in inv.SOURCE)
    if tv or shoe:
        check("Exactly one of each new product",len(tv)==len(shoe)==1)
        check("Count baseline plus two",len(rows)==len(baseline["items"])+2)
        check("TV price and warranty",tv[0]["price"]=="89 000 Ft" and tv[0]["gar"]=="12HÓ")
        check("Shoe price and sizes",shoe[0]["price"]=="29 900 Ft" and shoe[0]["sizes"]=="42, 43")
        check("Shoe model identified",bool(shoe[0]["model"]))
        check("Shoe product link found",bool(shoe[0].get("lookup_url") or shoe[0].get("links")))
        if not any(r["model"]==TV for r in previous["items"]):
            check("Both detected as new",tv[0]["new"] and shoe[0]["new"])
        stage="addition"
    else:
        check("Both test products absent",not tv and not shoe)
        check("Count returned to baseline",len(rows)==len(baseline["items"]))
        stage="deletion" if status.get("addition_scheduled_at") or status.get("addition_external_at") else "baseline"
    stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    report={"checked_at":stamp,"outcome":"success","event":event,"run_id":os.environ.get("GITHUB_RUN_ID"),"last_success_at":snap["updated_at"],"consecutive_failures":0,"item_count":len(rows),"stage":stage,"checks":checks,"addition_scheduled_at":status.get("addition_scheduled_at"),"deletion_scheduled_at":status.get("deletion_scheduled_at")}
    report["trigger_source"]="cron-job.org" if external else event
    report["addition_external_at"]=status.get("addition_external_at")
    report["deletion_external_at"]=status.get("deletion_external_at")
    if external:
        if stage=="addition" and not report["addition_external_at"]:report["addition_external_at"]=stamp
        if stage=="deletion":report["deletion_external_at"]=stamp
    if automatic:
        if event=="schedule" and stage=="addition" and not report["addition_scheduled_at"]:report["addition_scheduled_at"]=stamp
        if event=="schedule" and stage=="deletion":report["deletion_scheduled_at"]=stamp
        report["last_scheduled_at"]=stamp
        report["last_scheduled_outcome"]="success"
    inv.write_json(TEST/"sync-status.json",report)
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    handler=functools.partial(Quiet,directory=str(ROOT))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=shutil.which("google-chrome") or None)
                ctx=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                def route(r):
                    file=TEST/("sync-status.json" if "sync-status.json" in r.request.url else "catalog-live.json")
                    r.fulfill(status=200,content_type="application/json",headers={"Access-Control-Allow-Origin":"*"},body=file.read_text(encoding="utf-8"))
                ctx.route("https://raw.githubusercontent.com/meklod/leltar25/main/inventory-test/**",route)
                page=ctx.new_page()
                errors=[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/inventory-test/")
                expect(page.locator("#counter")).to_have_text(str(len(rows))+" találat",timeout=20000)
                check("Browser displays actual imported row count",True)
                if stage=="addition":
                    page.locator("#open-fresh").click()
                    if tv[0]["new"] and shoe[0]["new"]:
                        expect(page.locator("#results")).to_contain_text(TV)
                        expect(page.locator("#results")).to_contain_text(SKU)
                        check("Both appear in new products",True)
                    page.locator("#open-all").click()
                    page.locator("#category-open").click()
                    page.locator("#category-list button").filter(has_text="Elektronika és szórakoztatás").click()
                    page.locator("#category-list button").filter(has_text="TV").click()
                    expect(page.locator("#results")).to_contain_text(TV)
                    expect(page.locator("#results")).to_contain_text("89 000 Ft")
                    check("TV category and rendered price",True)
                    page.locator("#open-all").click()
                    page.locator("#q").fill(SKU)
                    expect(page.locator("#counter")).to_have_text("1 találat")
                    expect(page.locator("#results")).to_contain_text(shoe[0]["model"])
                    expect(page.locator("#results")).to_contain_text("29 900 Ft")
                    expect(page.locator("#results")).to_contain_text("42, 43")
                    check("Shoe model, size and price rendered",True)
                else:
                    page.locator("#q").fill(TV)
                    expect(page.locator("#counter")).to_have_text("0 találat")
                    page.locator("#q").fill(SKU)
                    expect(page.locator("#counter")).to_have_text("0 találat")
                    check("Both removed from browser",True)
                check("No browser JavaScript errors",not errors)
                browser.close()
        finally:server.shutdown()
    report["checks"]=checks
    inv.write_json(TEST/"sync-status.json",report)
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=="__main__":main()
