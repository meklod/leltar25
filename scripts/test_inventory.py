"""Isolated inventory integration test. Never writes to the production workbook or JSON."""
import datetime as dt
import functools
import http.server
import io
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
from openpyxl import Workbook
from playwright.sync_api import sync_playwright, expect
import sync_inventory as sync

ROOT=Path(__file__).resolve().parents[1]
SKU="DD1391-100"
BASE_SKU="IB1873-020"
BASE_LINK="https://www.nike.com/"
BASE=[
    {"row":4,"title":"PORSZÍVÓ","model":"TESZT alap porszívó","price":"10 000 Ft","new":False,"links":[],"cat":"Porszívók","gar":"","qty":""},
    {"row":1,"title":BASE_SKU,"model":"Nike Pegasus 42","price":"15 000 Ft","new":False,"links":[BASE_LINK],"cat":"Cipők","sizes":"41"},
]
def workbook(add):
    wb=Workbook()
    tech=wb.active; tech.title="Műszaki cikk"
    tech["B3"]="TIPUS/LEÍRÁS"; tech["C3"]="Gar."; tech["D3"]="Ár"
    tech.append(["PORSZÍVÓ","TESZT alap porszívó",None,10000])
    shoe=wb.create_sheet("CIPŐ")
    shoe.append([BASE_SKU,"41",15000]);shoe["A1"].hyperlink=BASE_LINK
    if add:
        tech.append(["TV","TESZT televízió",None,89000])
        shoe.append([SKU,"42",20000])
    out=io.BytesIO();wb.save(out);return out.getvalue()

def run_stage(root, add, stamp):
    payload=workbook(add)
    real_open=sync.urllib.request.urlopen
    def open_test(req,*args,**kwargs):
        url=getattr(req,"full_url",str(req))
        if url==sync.SOURCE: return io.BytesIO(payload)
        # SerpApi is not mocked: this is a real search.
        return real_open(req,*args,**kwargs)
    with patch.object(sync,"ROOT",root),patch.object(sync,"OUT",root/"catalog-live.json"),patch.object(sync,"NOW",stamp),patch.object(sync,"STAMP",stamp.isoformat(timespec="seconds")),patch.object(sync.urllib.request,"urlopen",side_effect=open_test):
        sync.main()
    return json.loads((root/"catalog-live.json").read_text(encoding="utf-8"))

def make_page():
    html=(ROOT/"index.html").read_text(encoding="utf-8")
    html=re.sub(r'(<script[^>]*id="catalog-data"[^>]*>).*?(</script>)',lambda m:m[1]+json.dumps(BASE,ensure_ascii=False)+m[2],html,flags=re.S)
    html=re.sub(r'<noscript>.*?</noscript>','<noscript>A tesztoldalhoz JavaScript szükséges.</noscript>',html,flags=re.S)
    html=re.sub(r'<link[^>]+rel="manifest"[^>]*>','',html)
    html=re.sub(r'<script id="leltar-pwa">.*?</script>','',html,flags=re.S)
    html=html.replace("LELTÁR25 · Katalógus","LELTÁR25 · TESZT").replace("Digitális termékkatalógus","TESZTKÖRNYEZET – NEM VALÓDI LELTÁR")
    html=html.replace('leltar25-live-inventory-v1','leltar25-test-inventory-v1')
    html=html.replace('https://raw.githubusercontent.com/meklod/leltar25/main/catalog-live.json','./test-catalog.json')
    html=html.replace('<body>','<body><div style="background:#7c2d12;color:white;padding:10px;text-align:center;font-weight:700">TESZTADATOK • Nem valódi készlet vagy ajánlat</div>')
    if 'main/catalog-live.json' in html or 'leltar25-live-inventory-v1' in html:
        raise AssertionError("Test UI still refers to production")
    return html

def browser_test(root,html,added,removed):
    (root/"test.html").write_text(html,encoding="utf-8")
    (root/"test-catalog.json").write_text(json.dumps(added),encoding="utf-8")
    handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root))
    with http.server.ThreadingHTTPServer(("127.0.0.1",0),handler) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":390,"height":844})
                errors=[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/test.html")
                expect(page.locator("#new-count")).to_contain_text("2 új termék",timeout=12000)
                tv=page.locator("#quick button").filter(has_text=re.compile(r"^tv$",re.I))
                expect(tv).to_have_count(1)
                tv.click()
                expect(page.locator("#results")).to_contain_text("TESZT televízió")
                page.locator("#quick button").filter(has_text=re.compile(r"^Cipők$")).click()
                expect(page.locator("#results")).to_contain_text(SKU)
                expect(page.locator("#results")).to_contain_text("20 000 Ft")
                expect(page.locator("#results")).to_contain_text("42")
                if next(x for x in added["items"] if x["title"]==SKU).get("lookup_url"):
                    expect(page.get_by_text("Azonosított terméklink",exact=True)).to_have_count(1)
                (root/"test-catalog.json").write_text(json.dumps(removed),encoding="utf-8")
                page.reload()
                expect(page.locator("#new-count")).to_contain_text("Nincs új termék",timeout=12000)
                expect(page.locator("#quick button").filter(has_text=re.compile(r"^tv$",re.I))).to_have_count(0)
                expect(page.locator("#results")).not_to_contain_text(SKU)
                assert not errors, "Browser errors: "+str(errors)
                browser.close()
        finally: server.shutdown()

def main():
    production=json.loads((ROOT/"catalog-live.json").read_text(encoding="utf-8"))
    assert not any(x["title"]==SKU for x in production["items"]), "Choose a SKU absent in production"
    assert os.environ.get("SERPAPI_KEY"),"SerpApi secret missing"
    before=(ROOT/"catalog-live.json").read_bytes()
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        (root/"index.html").write_text('<script id="catalog-data" type="application/json">'+json.dumps(BASE)+'</script>',encoding="utf-8")
        (root/"catalog-live.json").write_text(json.dumps({"items":BASE}),encoding="utf-8")
        stamp=dt.datetime.now(dt.timezone.utc)
        added=run_stage(root,True,stamp)
        shoe=next(x for x in added["items"] if x["title"]==SKU)
        tv=next(x for x in added["items"] if x["title"]=="TV")
        assert shoe["new"] and tv["new"] and shoe["price"]=="20 000 Ft" and shoe["sizes"]=="42" and tv["price"]=="89 000 Ft"
        assert added["shoe_lookup"]["count"]==1, "Expected exactly one real lookup attempt"
        removed=run_stage(root,False,stamp+dt.timedelta(seconds=2))
        assert not any(x["title"] in (SKU,"TV") for x in removed["items"])
        assert len(removed["items"])==2 and removed["shoe_lookup"]["count"]==1
        html=make_page()
        browser_test(root,html,added,removed)
        assert before==(ROOT/"catalog-live.json").read_bytes(),"Production JSON changed"
        assert shoe["model"] and shoe.get("lookup_url"),"Live SerpApi query did not yield a confident model and product link"
        assert "dunk" in shoe["model"].lower(),"Unexpected model from search"
        (ROOT/"test.html").write_text(html,encoding="utf-8")
        # No search cache or API metadata needed in the public test page.
        (ROOT/"test-catalog.json").write_text(json.dumps({"updated_at":added["updated_at"],"items":added["items"]},ensure_ascii=False),encoding="utf-8")
        report={"passed":True,"sku":SKU,"model":shoe["model"],"url":shoe["lookup_url"],"checks":["Real SerpApi search","XLSX import","new TV button","new shoe","price and size preserved","new flags","deleted items and category removed","mobile browser","production file unchanged"]}
        (ROOT/"test-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(report,ensure_ascii=False))
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:
            f.write("## Isolated test passed\n\n"+ "\n".join("- "+x for x in report["checks"])+"\n\nSKU: "+SKU+" → "+shoe["model"]+"\n")
if __name__=="__main__": main()
