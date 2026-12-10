import os
"""Import the public Google workbook and atomically publish a validated catalogue."""
import datetime as dt
import io
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from openpyxl import load_workbook
from shoe_lookup import compact, lookup_rows
from image_lookup import enrich_images
from product_lookup import enrich_products, search_images

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "catalog-live.json"
SOURCE = "https://docs.google.com/spreadsheets/d/1BNSH5SygU0ubMesoO9x5sLPbfrgz1usEpiscQHNgXFM/export?format=xlsx"
NOW = dt.datetime.now(dt.timezone.utc)
STAMP = NOW.isoformat(timespec="seconds")
MAX_BYTES = 12 * 1024 * 1024

def txt(value):
    return str(value if value is not None else "").strip()

def norm(value):
    return " ".join(unicodedata.normalize("NFKC", txt(value)).casefold().split())

def key(row):
    if row["cat"] == "Cipők":
        return ("shoe", compact(row["title"]), "")
    return ("tech", norm(row["title"]), norm(row["model"]))

def price(value):
    if value is None or value == "": return ""
    if isinstance(value, (int, float)):
        return f"{value:,.0f}".replace(",", " ") + " Ft"
    v = txt(value)
    if re.fullmatch(r"[\d\s\u00a0]+", v):
        return f"{int(re.sub(r'\s','',v)):,}".replace(",", " ") + " Ft"
    return v

def safe_link(value):
    try:
        raw = txt(value)
        if re.search(r"[\x00-\x20\x7f]", raw): return None
        u = urllib.parse.urlsplit(raw)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password: return None
        _ = u.port
        query = [(k,v) for k,v in urllib.parse.parse_qsl(u.query,keep_blank_values=True) if not (k.lower().startswith("utm_") or k.lower() in {"gclid","gbraid","wbraid","gad_source","gad_campaignid","srsltid","fbclid"})]
        return urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,urllib.parse.urlencode(query),u.fragment))
    except ValueError:
        return None

def links(cells):
    found=[]
    for c in cells:
        if c.hyperlink and c.hyperlink.target: found.append(c.hyperlink.target)
        if c.data_type=="f":
            m=re.match(r'=HYPERLINK\("([^"]+)"',txt(c.value),re.I)
            if m: found.append(m.group(1))
        if isinstance(c.value,str) and c.value.startswith(("https://","http://")): found.append(c.value)
    return list(dict.fromkeys(x for v in found if (x:=safe_link(v))))

def cell_value(cell, values):
    return values[cell.coordinate].value if cell.data_type=="f" else cell.value

def download_workbook():
    for attempt in range(3):
        try:
            url=SOURCE+"&_sync="+str(time.time_ns())
            req=urllib.request.Request(url,headers={"User-Agent":"LELTAR25 inventory sync/2.0","Cache-Control":"no-cache"})
            with urllib.request.urlopen(req,timeout=30) as response:
                payload=response.read(MAX_BYTES+1)
            if len(payload)>MAX_BYTES or not payload.startswith(b"PK"):
                raise ValueError("Invalid XLSX export")
            return payload
        except Exception as exc:
            print(f"Workbook download attempt {attempt+1}/3 failed ({type(exc).__name__}).")
            if attempt==2: raise RuntimeError("Workbook download unavailable; previous catalogue retained.") from None
            time.sleep(2*(attempt+1))

def parse_workbook(payload, known_rows):
    wb=load_workbook(io.BytesIO(payload),data_only=False)
    values=load_workbook(io.BytesIO(payload),data_only=True)
    if not {"Műszaki cikk","CIPŐ"}.issubset(wb.sheetnames):
        raise ValueError("Expected inventory worksheets missing.")
    tech,shoes=wb["Műszaki cikk"],wb["CIPŐ"]
    vt,vs=values["Műszaki cikk"],values["CIPŐ"]
    if "ÁR" not in txt(tech["D3"].value).upper() or "LEÍRÁS" not in txt(tech["B3"].value).upper():
        raise ValueError("Technical worksheet structure changed; refusing to overwrite.")
    known={key(r):r for r in known_rows}
    cats={norm(r["title"]):r["cat"] for r in known_rows if r["cat"]!="Cipők"}
    items=[]
    for cells in tech.iter_rows(min_row=4,max_col=5):
        a,b,c,d,e=cells
        title,model=txt(cell_value(a,vt)),txt(cell_value(b,vt))
        if not title or norm(title) in {"tipus","típus","összesen","total"}: continue
        category=cats.get(norm(title),title[:1].upper()+title[1:].lower())
        items.append({"row":a.row,"title":title,"model":model,"price":price(cell_value(d,vt)),"new":False,"links":links(cells),"cat":category,"gar":txt(cell_value(c,vt)),"qty":txt(cell_value(e,vt))})
    nt=len(items)
    for cells in shoes.iter_rows(min_row=1,max_col=3):
        a,b,c=cells
        sku=txt(cell_value(a,vs))
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9. /_-]{2,60}",sku) or not any(ch.isdigit() for ch in sku): continue
        row={"row":a.row,"title":sku,"model":"","price":price(cell_value(c,vs)),"new":False,"links":links(cells),"cat":"Cipők","sizes":txt(cell_value(b,vs)).strip(" ,")}
        old=known.get(key(row))
        if old: row["model"]=old.get("model","")
        items.append(row)
    return items,nt,len(items)-nt

def confirmed_import(previous, known_rows, fetch=download_workbook):
    items,nt,ns=parse_workbook(fetch(),known_rows)
    old_tech=sum(r["cat"]!="Cipők" for r in previous)
    old_shoes=len(previous)-old_tech
    # A large deletion or an empty worksheet needs a second independent, structurally
    # validated export. A transient truncated/mismatched export cannot wipe the catalogue.
    if (old_tech and nt<=old_tech//2) or (old_shoes and ns<=old_shoes//2):
        print("Large inventory decrease: confirming with a second XLSX export.")
        second,nt2,ns2=parse_workbook(fetch(),known_rows)
        if (nt,ns,items)!=(nt2,ns2,second):
            raise ValueError("Large inventory decrease not confirmed; previous catalogue retained.")
        print("Confirmed matching exports.")
    return items,nt,ns

def signature(row):
    return (row.get("price",""),row.get("gar",""),row.get("qty",""),row.get("sizes",""),tuple(row.get("links",[])))

def mark_new(items, previous, now):
    old_groups=defaultdict(list)
    new_groups=defaultdict(list)
    for row in previous: old_groups[key(row)].append(row)
    for row in items: new_groups[key(row)].append(row)
    stamp=now.isoformat(timespec="seconds")
    for identity, rows in new_groups.items():
        available=list(old_groups.get(identity,[]))
        matched={}
        # Match identical source metadata first, so a newly added duplicate cannot
        # steal the original row's age just because its spreadsheet position moved.
        for i,row in enumerate(rows):
            exact=[j for j,old in enumerate(available) if signature(old)==signature(row)]
            if exact:
                j=min(exact,key=lambda j:abs(available[j]["row"]-row["row"]))
                matched[i]=available.pop(j)
        for i,row in enumerate(rows):
            if i not in matched and available:
                j=min(range(len(available)),key=lambda j:abs(available[j]["row"]-row["row"]))
                matched[i]=available.pop(j)
        for i,row in enumerate(rows):
            row["new"]=False
            row.pop("new_since",None)
            old=matched.get(i)
            since=stamp if old is None else old.get("new_since")
            if since:
                try:
                    age=now-dt.datetime.fromisoformat(since)
                    if dt.timedelta(0)<=age<dt.timedelta(days=1):
                        row["new"]=True
                        row["new_since"]=since
                except (ValueError,TypeError):
                    pass

def write_json(path, data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    tmp.replace(path)

def main():
    html=(ROOT/"index.html").read_text(encoding="utf-8")
    initial=json.loads(re.search(r'<script[^>]*id="catalog-data"[^>]*>(.*?)</script>',html,re.S).group(1))
    previous_snapshot=json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"items":initial}
    prev=previous_snapshot["items"]
    items,nt,ns=confirmed_import(prev,initial+prev)
    mark_new(items,prev,NOW)
    prior_quota=previous_snapshot.get("shoe_lookup",{})
    prior_used=int(prior_quota.get("count",0)) if prior_quota.get("month")==NOW.strftime("%Y-%m") else 0
    lookup_state=lookup_rows(sorted(items,key=lambda r:not r.get("new")),previous_snapshot,NOW,safe_link)
    batch_size=18 if os.environ.get("IMAGE_BACKFILL")=="true" else 6
    remaining=max(0,batch_size-(lookup_state["count"]-prior_used))
    try:
        image_state=enrich_images(items,previous_snapshot,lookup_state,NOW)
    except Exception:
        # Image enrichment must never prevent a successful inventory import.
        image_state=previous_snapshot.get("image_lookup",{})
        print("Optional product previews unavailable; inventory retained.",flush=True)
    try:
        product_state=enrich_products(items,previous_snapshot,lookup_state,NOW,per_run=remaining,image_search_fn=search_images)
    except Exception:
        product_state=previous_snapshot.get("product_lookup",{})
        print("Optional product lookup unavailable; inventory retained.",flush=True)
    image_state={**image_state,"found":sum(bool(r.get("image_url")) for r in items),"total":len(items)}
    snapshot={"schema":2,"updated_at":STAMP,"items":items,"shoe_lookup":lookup_state,"image_lookup":image_state,"product_lookup":product_state}
    write_json(OUT,snapshot)
    print(f"Validated {nt} technical products and {ns} shoes.")

if __name__=="__main__":
    main()
