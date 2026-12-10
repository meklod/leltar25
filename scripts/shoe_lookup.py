"""Conservative SKU lookup. No credentials in source or logs."""
import datetime as dt
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

BRANDS = r"Nike|Air Jordan|Jordan|Adidas|New Balance|Puma|Asics|Reebok|Converse|Vans|Under Armour|Saucony|Hoka|Brooks|Mizuno|Salomon|On Running|Skechers"
FAMILIES = [
    r"(?:Nike\s+)?Air Max (?:[A-Za-z]+(?:\s+\d{1,4})?|\d{1,4})(?:\s+(?:Plus|SE|Essential))?",
    r"(?:Nike\s+)?(?:Pegasus|Vomero|Structure|Free Metcon|Metcon|Flex Runner|Cosmic Runner|V5 RNR|P-6000|Initiator|Revolution|Downshifter|InfinityRN)(?:\s+\d{1,2})?(?:\s+(?:Plus|Premium))?",
    r"(?:Nike\s+)?(?:Dunk|Air Force 1)(?:\s+(?:Low|High|Mid|Retro|SE|ESS)){0,3}",
    r"(?:Nike\s+)?(?:Zoom\s+)?(?:Mercurial|Phantom|Tiempo)(?:\s+(?:Vapor|Superfly|GX|Luna|Legend))?(?:\s+\d{1,2})?(?:\s+(?:Elite|Pro|Academy|Club|FG|AG|TF)){0,3}",
    r"(?:Air\s+)?Jordan\s+(?:\d{1,2}|Luka\s+\d{1,2}|Tatum\s+\d{1,2}|Spizike|Sixty Plus)(?:\s+(?:Low|Mid|High|Retro|SE)){0,3}",
    r"Adidas\s+(?:Samba|Gazelle|Campus|Superstar|Handball Spezial|Stan Smith|Ultraboost|Adizero|Terrex|Duramo)(?:\s+(?:OG|ADV|\d{1,4}|SL|Evo|Pro|Light)){0,3}",
    r"New Balance\s+\d{3,4}[A-Za-z]?(?:\s+v\d{1,2})?",
    r"Asics\s+(?:Gel[- ](?:Kayano|Nimbus|Cumulus|1130|NYC|Lyte)|Novablast|Superblast|GT-2000)(?:\s+\d{1,2})?",
]
OFFICIAL = ("nike.com","adidas.com","newbalance.com","puma.com","asics.com","reebok.com","converse.com","vans.com","hoka.com","brooksrunning.com","salomon.com","mizuno.com","skechers.com","underarmour.com")
def compact(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())
def sku_match(sku, value):
    tokens = re.sub(r"[^a-zA-Z0-9]+", " ", str(value)).split()
    target = compact(sku)
    if len(target)<5: return False
    return any(compact("".join(tokens[i:i+n]))==target for i in range(len(tokens)) for n in (1,2,3))
def domain(url):
    try:
        u=urllib.parse.urlsplit(url)
        if u.scheme not in ("http","https") or not u.hostname or u.username or u.password: return ""
        host=u.hostname.lower()
        return host[4:] if host.startswith("www.") else host
    except ValueError: return ""
def model_name(title, sku):
    title=re.sub(re.escape(sku), "", title, flags=re.I)
    for pattern in FAMILIES:
        m=re.search(r"(?<!\w)"+pattern+r"(?!\w)", title, re.I)
        if m:
            name=m.group(0).strip()
            if re.match(r"Air Max|Pegasus|Vomero|Structure|Free Metcon|Metcon|Flex Runner|Cosmic Runner|V5 RNR|P-6000|Initiator|Revolution|Downshifter|InfinityRN|Dunk|Air Force|Mercurial|Phantom|Tiempo|Zoom", name, re.I):
                name="Nike "+name
            return name
    # Other brands: only a clean product-name segment, not a shopping headline.
    part=re.split(r"\s+[|–—]\s+|\s+-\s+",title)[0].strip(" ,-")
    m=re.match(r"(?:"+BRANDS+r")\s+.{2,65}$",part,re.I)
    if m and not re.search(r"\b(?:buy|sale|price|shop|cipő|shoe[s]?|sneaker[s]?|men|women|férfi|női|akció|ár|review|size|online)\b",part,re.I):
        return part
    return ""
def choose(sku, results):
    candidates={}
    for hit in results[:12]:
        title=str(hit.get("title",""))
        link=str(hit.get("link",""))
        host=domain(link)
        if not host or not (sku_match(sku,title) or sku_match(sku,urllib.parse.unquote(link))): continue
        model=model_name(title,sku)
        if not model: continue
        k=compact(model)
        candidates.setdefault(k,[]).append((host,model,link))
    ranked=sorted(candidates.values(),key=lambda rows:len({r[0] for r in rows}),reverse=True)
    if not ranked: return None
    best=ranked[0]
    official=[r for r in best if any(r[0]==h or r[0].endswith("."+h) for h in OFFICIAL)]
    score=len({r[0] for r in best})
    if not official and score<2: return None
    if len(ranked)>1 and len({r[0] for r in ranked[1]})>=score and not official: return None
    chosen=official[0] if official else best[0]
    return {"model":chosen[1],"url":chosen[2]}
def lookup_rows(items, previous_snapshot, now, safe_link):
    state=previous_snapshot.get("shoe_lookup",{})
    month=now.strftime("%Y-%m")
    usage=int(state.get("count",0)) if state.get("month")==month else 0
    cache=dict(state.get("cache",{}))
    token=os.environ.get("SERPAPI_KEY","").strip()
    attempted=0
    for row in items:
        if row.get("cat")!="Cipők": continue
        sku=row["title"]
        code=compact(sku)
        entry=cache.get(code,{})
        if entry.get("model"):
            if not row.get("model"): row["model"]=entry["model"]
            if not row.get("links") and safe_link(entry.get("url","")): row["lookup_url"]=safe_link(entry["url"])
            continue
        if row.get("model") and row.get("links"): continue
        if not token or attempted>=3 or usage>=150: continue
        try:
            if entry.get("checked") and entry.get("status") in ("no_match","error") and now-dt.datetime.fromisoformat(entry["checked"])<(dt.timedelta(days=7) if entry["status"]=="no_match" else dt.timedelta(hours=6)): continue
        except ValueError: pass
        attempted+=1
        usage+=1
        cache[code]={"checked":now.isoformat(timespec="seconds")}
        try:
            params={"engine":"google","q":'"'+sku+'" shoe sneakers',"hl":"en","gl":"us","api_key":token}
            url="https://serpapi.com/search.json?"+urllib.parse.urlencode(params)
            req=urllib.request.Request(url,headers={"User-Agent":"LELTAR25 inventory sync/1.0"})
            with urllib.request.urlopen(req,timeout=15) as response:
                result=json.loads(response.read(2*1024*1024))
            if result.get("error"):
                cache[code]["status"]="error"
                print("Search service returned an error.")
                break
            cache[code]["status"]="no_match"
            match=choose(sku,result.get("organic_results",[]))
            if match:
                cache[code].update(match)
                cache[code]["status"]="matched"
                if not row.get("model"): row["model"]=match["model"]
                if not row.get("links") and safe_link(match["url"]): row["lookup_url"]=safe_link(match["url"])
        except urllib.error.HTTPError as exc:
            cache[code]["status"]="error"
            print(f"Search service HTTP status: {exc.code}")
            break
        except Exception:
            cache[code]["status"]="error"
            # Do not log request URLs or API keys. Inventory sync still succeeds.
            print("Optional shoe lookup unavailable; retaining inventory data.")
            break
    if not token: print("Optional shoe search disabled: SERPAPI_KEY not configured.")
    else: print(f"Shoe lookup: {attempted} attempted; {usage}/150 monthly local limit.")
    return {"month":month,"count":usage,"cache":cache}
