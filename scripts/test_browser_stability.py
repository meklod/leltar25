"""Browser regression checks on isolated local data, never on the public catalogue."""
import datetime as dt
import functools
import http.server
import json
import re
import shutil
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
def main():
    base=json.loads((ROOT/"catalog-live.json").read_text(encoding="utf-8"))
    rows=[dict(x,new=False) for x in base["items"]]
    for x in rows:x.pop("new_since",None)
    now=dt.datetime.now(dt.timezone.utc)
    stamp=(now-dt.timedelta(seconds=5)).isoformat()
    recent=now.isoformat()
    expired=(now-dt.timedelta(hours=25)).isoformat()
    def row(id,title,cat,new_since):
        return {"row":id,"title":title,"model":title+" AUDIT TEST","price":"89 000 Ft","new":True,"new_since":new_since,"links":[],"cat":cat}
    tv=row(9001,"TV AUDIT","TV audit",recent)
    tv["image_url"]="https://images.example.test/tv.png"
    tv["image_source"]="https://example.test/tv"
    unknown=row(9002,"AKVÁRIUM AUDIT","Akvárium audit",recent)
    old=row(9003,"RÉGI AUDIT","Régi audit",expired)
    active={"schema":2,"updated_at":stamp,"items":rows+[tv,unknown,old],"shoe_lookup":{"month":now.strftime("%Y-%m"),"count":2,"limit":None,"configured":True,"result":"not_needed","pending":0,"cache":{}}}
    health={"checked_at":stamp,"outcome":"success","event":"schedule","consecutive_failures":0}
    checks=[]
    def checked(name):checks.append(name);print("PASS: "+name)
    with tempfile.TemporaryDirectory() as tmp:
        parent=Path(tmp);site=parent/"leltar25";site.mkdir()
        for name in ("index.html","manifest.webmanifest","sw.js","leltar-icon-192.png","leltar-icon-512.png","leltar-icon-180.png"):
            shutil.copyfile(ROOT/name,site/name)
        (site/"catalog-live.json").write_text(json.dumps(active),encoding="utf-8")
        (site/"sync-status.json").write_text(json.dumps(health),encoding="utf-8")
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self,*args):pass
        handler=functools.partial(Quiet,directory=str(parent))
        with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as p:
                    browser=p.chromium.launch(executable_path=shutil.which('google-chrome') or None)
                    context=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                    def route(r):
                        value=health if "sync-status.json" in r.request.url else active
                        r.fulfill(status=200,content_type="application/json",headers={"Access-Control-Allow-Origin":"*"},body=json.dumps(value))
                    context.route("https://raw.githubusercontent.com/**",route)
                    # Local fixture: real valid raster, no external image traffic required.
                    import base64
                    png=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a0uUAAAAASUVORK5CYII=")
                    context.route("https://images.example.test/**",lambda r:r.fulfill(status=200,content_type="image/png",body=png))
                    page=context.new_page()
                    errors=[]
                    page.on("pageerror",lambda e: errors.append(str(e)))
                    page.goto(f"http://127.0.0.1:{server.server_port}/leltar25/")
                    expect(page.locator("#counter")).to_have_text(str(len(rows)+3)+" találat",timeout=20000);checked("live JSON snapshot")
                    expect(page.locator("#new-count")).to_have_text("2 új termék");checked("24h expiry on browser")
                    page.locator("#category-open").click()
                    expect(page.locator("#category-sheet")).to_be_visible()
                    assert page.evaluate("document.documentElement.classList.contains('category-modal-open')")
                    checked("category sheet open and scroll lock")
                    expect(page.locator("#category-title")).to_have_text("Kategóriák")
                    expect(page.locator("#category-list .category-option")).to_have_count(12)
                    checked("11 main categories")
                    page.get_by_role("button",name="Elektronika és szórakoztatás – alkategóriák megnyitása",exact=True).click()
                    expect(page.locator("#category-title")).to_have_text("Elektronika és szórakoztatás")
                    expect(page.locator("#category-list")).to_contain_text("TV audit")
                    checked("new TV classification")
                    page.locator("#category-list button").filter(has_text="TV audit").click()
                    expect(page.locator("#category-sheet")).not_to_be_visible()
                    expect(page.locator("#counter")).to_have_text("1 találat")
                    assert not page.evaluate("document.documentElement.classList.contains('category-modal-open')")
                    checked("subcategory selection and scroll restore")
                    expect(page.locator("#results .product-thumb")).to_have_count(1)
                    expect(page.locator("#results .product-thumb")).to_be_disabled()
                    checked("small or unavailable product preview stays a placeholder")
                    page.locator("#category-open").click()
                    page.locator("#category-search").fill("akvarium")
                    expect(page.locator("#category-list")).to_contain_text("Akvárium audit")
                    expect(page.locator("#category-list")).to_contain_text("Egyéb termékek")
                    checked("accent insensitive global category search")
                    page.locator("#category-list button").filter(has_text="Akvárium audit").click()
                    expect(page.locator("#counter")).to_have_text("1 találat");checked("unknown category selection")
                    page.locator("#category-open").click()
                    page.get_by_role("button",name="Cipők – alkategóriák megnyitása",exact=True).click()
                    page.locator("#category-back").click()
                    expect(page.locator("#category-title")).to_have_text("Kategóriák");checked("back navigation")
                    page.locator("#category-list .category-option").filter(has_text=re.compile(r"^Cipők")).click()
                    expect(page.locator("#category-sheet")).not_to_be_visible()
                    checked("one tap category selection")
                    expect(page.locator("#counter")).to_have_text(str(sum(x["cat"] in ("Cipők","Munkavédelmi cipők") for x in rows))+" találat")
                    checked("whole main category selection")
                    page.locator("#open-all").click()
                    expect(page.locator("#counter")).to_have_text(str(len(rows)+3)+" találat")
                    page.locator("#open-fresh").click()
                    expect(page.locator("#counter")).to_have_text("2 találat")
                    checked("new products shortcut")
                    page.locator("#open-all").click()
                    page.locator("#q").fill("akvarium")
                    expect(page.locator("#counter")).to_have_text("1 találat")
                    checked("product search")
                    page.locator("#search-clear").click()
                    expect(page.locator("#counter")).to_have_text(str(len(rows)+3)+" találat")
                    expect(page.locator("#search-clear")).not_to_be_visible()
                    checked("clear search")
                    page.locator("#filter-open").click()
                    expect(page.locator("#filter-sheet")).to_be_visible()
                    assert page.evaluate("document.documentElement.classList.contains('category-modal-open')")
                    page.locator("#new-only").click()
                    expect(page.locator("#counter")).to_have_text("2 találat")
                    page.locator("#filters button[type=reset]").click()
                    expect(page.locator("#counter")).to_have_text(str(len(rows)+3)+" találat")
                    checked("reset filters in sheet")
                    page.locator("#sort").select_option("asc")
                    page.locator("#filter-done").click()
                    expect(page.locator("#filter-sheet")).not_to_be_visible()
                    assert not page.evaluate("document.documentElement.classList.contains('category-modal-open')")
                    checked("filter sheet closes and releases scroll")
                    prices=page.locator("#results .price:not(.missing)").all_text_contents()
                    values=[int(re.sub(r"\D","",x)) for x in prices if re.fullmatch(r"[\d\s]+ Ft",x)]
                    assert values==sorted(values)
                    checked("price sort")
                    page.evaluate("window.scrollTo(0, 900)")
                    page.wait_for_timeout(150)
                    assert page.locator(".search-area").bounding_box()["y"] < 100
                    checked("sticky search")
                    page.locator("#open-all").click()
                    page.locator("#health-open").click()
                    expect(page.locator("#health-sheet")).to_be_visible()
                    expect(page.locator("#health-list")).to_contain_text("időzített")
                    expect(page.locator("#health-list")).to_contain_text("2 keresés")
                    expect(page.locator("#health-list")).to_contain_text("Időzített szinkron (15 percenként)")
                    checked("actual health data")
                    page.locator("#health-close").click()
                    page.locator("#category-open").click()
                    active["updated_at"]=now.isoformat()
                    active["items"]=rows
                    (site/"catalog-live.json").write_text(json.dumps(active),encoding="utf-8")
                    page.evaluate("window.dispatchEvent(new Event('online'))")
                    expect(page.locator("#new-count")).to_have_text("Nincs új termék",timeout=15000)
                    expect(page.locator("#category-list")).not_to_contain_text("ÚJ TERMÉKEK KATEGÓRIÁI")
                    checked("deleted products and categories updated in open sheet")
                    page.locator("#category-close").click()
                    expect(page.locator("#counter")).to_have_text(str(len(rows))+" találat")
                    page.evaluate("navigator.serviceWorker.ready")
                    page.wait_for_function("navigator.serviceWorker.controller !== null",timeout=15000)
                    context.set_offline(True)
                    page.reload(wait_until="domcontentloaded")
                    expect(page.locator("#counter")).to_have_text(str(len(rows))+" találat",timeout=15000)
                    expect(page.locator("#pwa-status")).to_contain_text("Offline")
                    checked("offline reopen with saved catalogue")
                    page.locator("#category-open").click()
                    expect(page.locator("#category-sheet")).to_be_visible()
                    page.locator("#category-close").click()
                    checked("offline category picker")
                    assert not errors, "Browser JS errors: "+str(errors)
                    checked("no JavaScript runtime errors")
                    browser.close()
            finally:server.shutdown()
    print(f"Browser regression checks passed: {len(checks)}")
if __name__=="__main__":main()
