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
def site_identity(host):
    parts=host.split(".")
    suffix=".".join(parts[-2:])
    return ".".join(parts[-3:]) if suffix in {"co.uk","com.au","co.nz","co.jp","com.br","co.za"} and len(parts)>2 else suffix

def choose(sku, results):
    candidates={}
    for hit in results[:12]:
        title=str(hit.get("title",""))
        link=str(hit.get("link",""))
        host=domain(link)
        if not host or not (sku_match(sku,title) or sku_match(sku,urllib.parse.unquote(link))): continue
        path=urllib.parse.urlsplit(link).path
        if re.search(r"/(?:search|category|collections?|catalog)(?:/|$)",path,re.I): continue
        model=model_name(title,sku)
        if not model: continue
        official=any(host==h or host.endswith("."+h) for h in OFFICIAL)
        candidates.setdefault(compact(model),[]).append((host,model,link,official))
    if not candidates: return None
    official_groups=[rows for rows in candidates.values() if any(r[3] for r in rows)]
    if len(official_groups)>1: return None
    if official_groups:
        chosen=next(r for r in official_groups[0] if r[3])
    else:
        score=lambda rows:len({site_identity(r[0]) for r in rows})
        ranked=sorted(candidates.values(),key=score,reverse=True)
        if score(ranked[0])<2 or (len(ranked)>1 and score(ranked[1])>=score(ranked[0])): return None
        chosen=ranked[0][0]
    return {"model":chosen[1],"url":chosen[2]}

def recent(stamp, now, delta):
    try:
        age=now-dt.datetime.fromisoformat(stamp)
        return dt.timedelta(0)<=age<delta
    except (ValueError,TypeError):
        return False

def _legacy_search_token():
    # Deliberately ignore any previously configured API key.
    return ""

def lookup_rows(items, previous_snapshot, now, safe_link):
    state=previous_snapshot.get("shoe_lookup",{})
    month=now.strftime("%Y-%m")
    usage=int(state.get("count",0)) if state.get("month")==month else 0
    cache=dict(state.get("cache",{}))
    token=_legacy_search_token()
    attempted=0
    last_success=state.get("last_success_at")
    last_error=state.get("last_error_at")
    last_attempt=state.get("last_attempt_at")
    cooldown=recent(last_error,now,dt.timedelta(hours=6))
    result_status="not_needed" if token else "not_configured"
    pending=0
    attempted_codes=set()
    ordered=sorted(items,key=lambda row:(not bool(row.get("new")),cache.get(compact(row.get("title","")),{}).get("checked") or ""))
    for row in ordered:
        if row.get("cat")!="Cipők": continue
        sku=row["title"]
        code=compact(sku)
        entry=cache.get(code,{})
        if entry.get("model"):
            if not row.get("model"): row["model"]=entry["model"]
            if not row.get("links") and safe_link(entry.get("url","")): row["lookup_url"]=safe_link(entry["url"])
        if row.get("model") and (row.get("links") or row.get("lookup_url")): continue
        pending+=1
        if not token or attempted>=3 or cooldown: continue
        if code in attempted_codes:continue
        if entry.get("status")=="error" and recent(entry.get("checked"),now,dt.timedelta(hours=6)):
            continue
        attempted_codes.add(code)
        attempted+=1
        usage+=1
        stamp=now.isoformat(timespec="seconds")
        last_attempt=stamp
        cache[code]={"checked":stamp}
        try:
            params={"engine":"google","q":'"'+sku+'" shoe sneakers',"hl":"en","gl":"us","api_key":token}
            url="https://serpapi.com/search.json?"+urllib.parse.urlencode(params)
            req=urllib.request.Request(url,headers={"User-Agent":"LELTAR25 inventory sync/2.0"})
            with urllib.request.urlopen(req,timeout=15) as response:
                result=json.loads(response.read(2*1024*1024))
            if result.get("error"):
                raise RuntimeError("Search provider rejected request")
            last_success=stamp
            last_error=None
            result_status="ok"
            cache[code]["status"]="no_match"
            match=choose(sku,result.get("organic_results",[]))
            if match and safe_link(match["url"]):
                cache[code].update(match)
                cache[code]["status"]="matched"
                if not row.get("model"): row["model"]=match["model"]
                if not row.get("links"): row["lookup_url"]=safe_link(match["url"])
                pending-=1
        except Exception as exc:
            cache[code]["status"]="error"
            last_error=stamp
            cooldown=True
            result_status="error"
            if isinstance(exc,urllib.error.HTTPError):
                print(f"Search service HTTP status: {exc.code}")
            else:
                print("Optional shoe lookup unavailable; retaining inventory data.")
            # Keep applying cached matches to later rows even if the API is down.
    if token and not attempted and pending:
        result_status="cooldown" if cooldown else "deferred"
    print(f"Shoe lookup: {attempted} attempted; {usage} monthly searches (no local cap); {result_status}.")
    return {"month":month,"count":usage,"limit":None,"cache":cache,"configured":bool(token),"result":result_status,"pending":pending,"last_success_at":last_success,"last_error_at":last_error,"last_attempt_at":last_attempt}
