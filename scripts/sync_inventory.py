"""Read the public inventory workbook without credentials and publish a validated JSON snapshot."""
import datetime as dt
import io
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from openpyxl import load_workbook
from shoe_lookup import lookup_rows

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "catalog-live.json"
SOURCE = "https://docs.google.com/spreadsheets/d/1BNSH5SygU0ubMesoO9x5sLPbfrgz1usEpiscQHNgXFM/export?format=xlsx"
NOW = dt.datetime.now(dt.timezone.utc)
STAMP = NOW.isoformat(timespec="seconds")
def txt(value):
    return str(value if value is not None else "").strip()
def norm(value):
    return " ".join(unicodedata.normalize("NFKC", txt(value)).casefold().split())
def key(row):
    return (norm(row["cat"] == "Cipők" and "Cipők" or "Műszaki"), norm(row["title"]), "" if row["cat"] == "Cipők" else norm(row["model"]))
def price(value):
    if value is None or value == "": return ""
    if isinstance(value, (int, float)):
        return f"{value:,.0f}".replace(",", " ") + " Ft"
    v = txt(value)
    if re.fullmatch(r"[\d\s\u00a0]+",v):
        return f"{int(re.sub(r'\s','',v)):,}".replace(",", " ") + " Ft"
    return v
def safe_link(value):
    try:
        u=urllib.parse.urlsplit(txt(value))
        if u.scheme not in ("http","https") or not u.hostname or u.username or u.password: return None
        query=[(k,v) for k,v in urllib.parse.parse_qsl(u.query,keep_blank_values=True) if not (k.lower().startswith("utm_") or k.lower() in {"gclid","gbraid","wbraid","gad_source","gad_campaignid","srsltid","fbclid"})]
        return urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,urllib.parse.urlencode(query),u.fragment))
    except ValueError: return None
def links(cells):
    found=[]
    for c in cells:
        if c.hyperlink and c.hyperlink.target: found.append(c.hyperlink.target)
        if c.data_type=="f":
            m=re.match(r'=HYPERLINK\("([^"]+)"',txt(c.value),re.I)
            if m: found.append(m.group(1))
        if isinstance(c.value,str) and c.value.startswith(("https://","http://")): found.append(c.value)
    return list(dict.fromkeys(x for v in found if (x:=safe_link(v))))
def main():
    html=(ROOT/"index.html").read_text(encoding="utf-8")
    initial=json.loads(re.search(r'<script[^>]*id="catalog-data"[^>]*>(.*?)</script>',html,re.S).group(1))
    previous_snapshot=json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"items":initial}
    prev=previous_snapshot["items"]
    known={key(r):r for r in initial+prev}
    cats={norm(r["title"]):r["cat"] for r in initial+prev if r["cat"]!="Cipők"}
    req=urllib.request.Request(SOURCE,headers={"User-Agent":"LELTAR25 inventory sync/1.0"})
    with urllib.request.urlopen(req,timeout=60) as response:
        payload=response.read(12*1024*1024+1)
    if len(payload)>12*1024*1024 or not payload.startswith(b"PK"):
        raise ValueError("Anonymous Google XLSX export unavailable; retaining previous catalogue.")
    wb=load_workbook(io.BytesIO(payload),data_only=False)
    if not {"Műszaki cikk","CIPŐ"}.issubset(wb.sheetnames):
        raise ValueError("Expected inventory worksheets missing.")
    tech,shoes=wb["Műszaki cikk"],wb["CIPŐ"]
    if "ÁR" not in txt(tech["D3"].value).upper() or "LEÍRÁS" not in txt(tech["B3"].value).upper():
        raise ValueError("Technical worksheet structure changed; refusing to overwrite.")
    items=[]
    for cells in tech.iter_rows(min_row=4,max_col=5):
        a,b,c,d,e=cells
        title,model=txt(a.value),txt(b.value)
        if not title or not model: continue
        if norm(title) in {"tipus","típus","összesen","total"}: continue
        row={"row":a.row,"title":title,"model":model,"price":price(d.value),"new":False,"links":links(cells),"cat":cats.get(norm(title),title[:1].upper()+title[1:].lower()),"gar":txt(c.value),"qty":txt(e.value)}
        items.append(row)
    nt=len(items)
    for cells in shoes.iter_rows(min_row=1,max_col=3):
        a,b,c=cells
        sku=txt(a.value)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9. /_-]{2,60}",sku) or not any(ch.isdigit() for ch in sku): continue
        row={"row":a.row,"title":sku,"model":"","price":price(c.value),"new":False,"links":links(cells),"cat":"Cipők","sizes":txt(b.value).strip(" ,")}
        old=known.get(key(row))
        if old: row["model"]=old.get("model","")
        items.append(row)
    ns=len(items)-nt
    old_tech=sum(r["cat"]!="Cipők" for r in prev)
    old_shoes=len(prev)-old_tech
    if nt<max(1,old_tech//2) or ns<max(1,old_shoes//2):
        raise ValueError("Unexpectedly sparse worksheet; retaining previous catalogue.")
    previous={key(r):r for r in prev}
    for r in items:
        old=previous.get(key(r))
        if old is None:
            r["new_since"]=STAMP
        elif old.get("new_since"):
            r["new_since"]=old["new_since"]
        if r.get("new_since"):
            r["new"]=NOW-dt.datetime.fromisoformat(r["new_since"])<dt.timedelta(days=1)
            if not r["new"]: r.pop("new_since")
    lookup_state=lookup_rows(items,previous_snapshot,NOW,safe_link)
    snapshot={"updated_at":STAMP,"items":items,"shoe_lookup":lookup_state}
    tmp=OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    tmp.replace(OUT)
    print(f"Validated {nt} technical products and {ns} shoes.")
if __name__=="__main__":
    main()
