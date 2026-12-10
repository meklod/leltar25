"""Alternative product pages and previews, sharing the existing SerpAPI budget."""
import datetime as dt
import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
import unicodedata
from shoe_lookup import compact, sku_match, site_identity, domain, recent
from image_lookup import https_url, usable_image, lookup_page, reject_preview

PER_RUN=6
MAKERS=("midea.com","bosch-home.com","bosch.com","bauknecht.de","beko.com","samsung.com","lg.com","philips.com","electrolux.com","makita.com","makita.hu","grundig.com","ariete.net","nike.com","adidas.com","puma.com","sony.com","hisense.com","haier.com","whirlpool.com","gorenje.com","asus.com","lenovo.com","hp.com","dell.com","acer.com","jbl.com")
def identity(row):
    raw=row.get("title","") if row.get("cat")=="Cipők" else row.get("title","")+"|"+row.get("model","")
    return hashlib.sha256(raw.casefold().strip().encode()).hexdigest()[:32]

def model_code(row):
    if row.get("cat")=="Cipők":
        sku=row.get("title","").strip()
        return sku if len(compact(sku))>=5 and re.search(r"\d",sku) else ""
    prefix=re.split(r"[,;]",row.get("model",""),maxsplit=1)[0].strip()
    tokens=re.findall(r"[A-Za-z0-9][A-Za-z0-9./+_-]*",prefix)
    # Manufacturer model designations often contain spaces (e.g. DBIF 93 LB X).
    if len(tokens)>=3 and tokens[0].lower() in ("bauknecht","beko","indesit") and len(tokens)<=7:
        code=" ".join(tokens[1:])
        if len(compact(code))>=5 and re.search(r"\d",code) and not re.search(r"\b(?:KG|LITER|CM|WATT)\b",code,re.I):return code
    # Short codes must include a recognizable brand to avoid generic matches.
    if len(tokens)>=2 and tokens[0].lower() in ("girmi","sonoff") and len(compact(tokens[-1]))>=4:
        return tokens[0]+" "+tokens[-1]
    for n,token in enumerate(tokens):
        code=compact(token)
        if re.fullmatch(r"\d+(?:dbos|db|pcs|pack|kg|cm|mm|w|kw|liter|l|v|mah|hz|m|inch)(?:\d+(?:cm|mm|m|kg|db))?",code) or re.fullmatch(r"\d+(?:x\d+)+(?:m|cm|mm)?",code):continue
        if len(code)>=5 and re.search(r"[a-z]",code) and re.search(r"\d",code) and not re.fullmatch(r"\d+(?:l|liter|kg|w|kw|cm|mm|db|v|mah|hz|inch)",code):
            return token
        if n>0 and token.isdigit() and len(token)>=4 and n+1<len(tokens) and re.fullmatch(r"[A-Za-z]{2,6}",tokens[n+1]):
            return " ".join(tokens[n-1:n+2])
    return ""

def exact_code(code,value):
    tokens=re.findall(r"[A-Za-z0-9]+",str(value))
    target=compact(code)
    return len(target)>=5 and any(compact("".join(tokens[i:i+n]))==target for i in range(len(tokens)) for n in range(1,8))

def choose(row,results):
    code=model_code(row)
    if not code:return []
    candidates=[]
    for hit in results[:12]:
        if not isinstance(hit,dict):continue
        title=str(hit.get("title",""))
        link=https_url(hit.get("link"))
        if not link or reject_preview(row,link,hit.get("thumbnail")) or not exact_code(code,title):continue
        host=domain(link)
        path=urllib.parse.unquote(urllib.parse.urlsplit(link).path)
        if path in ("","/") or re.search(r"/(?:search|category|collections?|catalog|forum|blog)(?:/|$)",path,re.I):continue
        official=any(host==x or host.endswith("."+x) for x in MAKERS)
        in_url=exact_code(code,path)
        candidates.append((official,in_url,host,link,hit))
    if not candidates:return []
    # Exact title code plus manufacturer, or agreement of independent sites.
    if not any(x[0] for x in candidates) and len({site_identity(x[2]) for x in candidates})<2:return []
    candidates.sort(key=lambda x:(x[0],x[1]),reverse=True)
    unique={}
    for official,in_url,host,link,hit in candidates:
        unique.setdefault(link,{"link":link,"thumbnail":hit.get("thumbnail"),"confidence":"manufacturer" if official else "corroborated"})
    return list(unique.values())[:3]

def search(row,token):
    code=model_code(row)
    hint=(row.get("model","") if row.get("cat")!="Cipők" else "shoe sneakers").split(",")[0][:100]
    params={"engine":"google","q":'"'+code+'" '+hint,"hl":"en","gl":"us","api_key":token}
    req=urllib.request.Request("https://serpapi.com/search.json?"+urllib.parse.urlencode(params),headers={"User-Agent":"LELTAR25 inventory sync/3.4"})
    with urllib.request.urlopen(req,timeout=15) as response:
        result=json.loads(response.read(2*1024*1024))
    if result.get("error"):raise RuntimeError("Search provider rejected request")
    return result.get("organic_results",[])

def descriptive_query(row):
    if row.get("cat")=="Cipők":return row.get("title","")+" sneakers"
    model=row.get("model","").split(",")[0].strip()
    return (model+" "+row.get("title","")).strip()[:180]

def words(value):
    clean=unicodedata.normalize("NFKD",str(value).casefold())
    clean="".join(c for c in clean if not unicodedata.combining(c))
    return set(re.findall(r"[a-z0-9]{3,}",clean))

def choose_image(row,results):
    code=model_code(row)
    model=row.get("model","").split(",")[0].strip()
    terms=words(model)-{"eredeti","dobozos","dobozaban","generic","termek","uj","fekete","feher","piros"}
    candidates=[]
    for hit in results[:30]:
        if not isinstance(hit,dict):continue
        link=https_url(hit.get("link"))
        title=str(hit.get("title",""))
        if not link or reject_preview(row,link,hit.get("original") or hit.get("thumbnail")):continue
        exact=bool(code and exact_code(code,title))
        overlap=terms & words(title)
        # Approximate matches need at least two meaningful descriptive words.
        # Approximate photos are not published as real product photos.
        if not exact:continue
        image=usable_image(hit.get("original"),link) or usable_image(hit.get("thumbnail"),link)
        if image:candidates.append((exact,len(overlap),link,image))
    if not candidates:return None
    exact,_,link,image=max(candidates,key=lambda x:(x[0],x[1]))
    return {"link":link,"image_url":image,"source":link,"confidence":"image_exact" if exact else "image_approximate","status":"matched"}

def search_images(row,token):
    params={"engine":"google_images","q":descriptive_query(row),"hl":"en","gl":"us","api_key":token}
    req=urllib.request.Request("https://serpapi.com/search.json?"+urllib.parse.urlencode(params),headers={"User-Agent":"LELTAR25 inventory sync/3.8"})
    with urllib.request.urlopen(req,timeout=15) as response:
        result=json.loads(response.read(4*1024*1024))
    if result.get("error"):raise RuntimeError("Search provider rejected request")
    return result.get("images_results",[])

def apply(row,entry):
    if entry.get("confidence")=="image_approximate" or reject_preview(row,entry.get("source") or entry.get("link"),entry.get("image_url")):return
    link=https_url(entry.get("link"))
    if link and not row.get("links") and not row.get("lookup_url"):row["lookup_url"]=link
    image=usable_image(entry.get("image_url"),link or "")
    if image and not row.get("image_url"):
        row["image_url"]=image
        row["image_source"]=https_url(entry.get("source")) or link
        if entry.get("confidence")=="image_approximate":row["image_confidence"]="approximate"

def apply_generated(row):
    # Explicit, curated AI illustration for a known unlinked item, not a real photo.
    if row.get("image_url") or row.get("links") or row.get("lookup_url") or model_code(row):return
    if row.get("title","").strip().casefold()=="munkavédelmi cipő" and row.get("model","").strip().casefold()=="cerva yuwill mf esd, s1p sandal,":
        row["image_url"]="https://meklod.github.io/leltar25/images/ai-cerva-yuwill.webp"
        row["image_confidence"]="generated"

def complete(row):
    return bool(row.get("image_url") and (row.get("links") or row.get("lookup_url") or row.get("image_confidence")=="generated"))

def enrich_products(items,previous,quota,now,search_fn=search,fetch=lookup_page,per_run=PER_RUN,image_search_fn=None):
    old=previous.get("product_lookup",{}).get("cache",{})
    # Preserve cached successful matches for active identities only.
    active={identity(r) for r in items}
    cache={k:v for k,v in old.items() if k in active and isinstance(v,dict)}
    for row in items:
        k=identity(row);entry=cache.get(k,{})
        if entry.get("confidence")=="image_approximate" or reject_preview(row,entry.get("source") or entry.get("link"),entry.get("image_url")):
            cache.pop(k,None)
    token=os.environ.get("SERPAPI_KEY","").strip()
    stamp=now.isoformat(timespec="seconds")
    used=int(quota.get("count",0))
    attempted=0
    cooldown=recent(quota.get("last_error_at"),now,dt.timedelta(hours=6))
    result="not_needed" if token else "not_configured"
    for r in items:
        apply(r,cache.get(identity(r),{}))
        apply_generated(r)
    # New rows first; within each group retry oldest or never checked first.
    attempted_keys=set()
    candidates=sorted(items,key=lambda r:(not bool(r.get("new")),cache.get(identity(r),{}).get("checked") or ""))
    for row in candidates:
        key=identity(row);entry=cache.get(key,{})
        use_images=bool(image_search_fn and model_code(row) and not row.get("image_url") and entry.get("status") in ("no_match","link_only"))
        if complete(row) or (not model_code(row) and not use_images):continue
        if not token or cooldown or attempted>=per_run:continue
        if key in attempted_keys:continue
        if entry.get("status")=="error" and recent(entry.get("checked"),now,dt.timedelta(hours=6)):continue
        attempted_keys.add(key)
        attempted+=1;used+=1;quota["count"]=used;quota["last_attempt_at"]=stamp
        try:
            if use_images:
                match=choose_image(row,image_search_fn(row,token))
                cache[key]={**entry,"checked":stamp,"status":"no_match",**(match or {})}
                quota["last_success_at"]=stamp;quota["last_error_at"]=None;result="ok"
                apply(row,cache[key])
                continue
            hits=choose(row,search_fn(row,token))
            quota["last_success_at"]=stamp;quota["last_error_at"]=None;result="ok"
            current={**entry,"checked":stamp,"status":"no_match"}
            for hit in hits:
                link=hit["link"]
                current.setdefault("link",link)
                current["confidence"]=hit["confidence"]
                if row.get("image_url"):
                    current["status"]="matched";break
                try:preview=fetch(link)
                except Exception:preview=None
                image=usable_image(preview.get("url"),link) if isinstance(preview,dict) else None
                if not image:image=usable_image(hit.get("thumbnail"),link)
                if image and not reject_preview(row,link,image):
                    current.update({"link":link,"image_url":image,"source":https_url(preview.get("source")) or link if isinstance(preview,dict) else link,"status":"matched"})
                    break
            if hits and current["status"]!="matched":current["status"]="link_only"
            cache[key]=current
            apply(row,current)
        except Exception:
            cache[key]={**entry,"checked":stamp,"status":"error"}
            quota["last_error_at"]=stamp;cooldown=True;result="error"
            print("Optional alternative product lookup unavailable; inventory retained.",flush=True)
    for row in items:apply(row,cache.get(identity(row),{}))
    pending=sum(not complete(r) for r in items)
    eligible=sum(not complete(r) and bool(model_code(r)) for r in items)
    if token and not attempted and eligible:result="cooldown" if cooldown else "deferred"
    print(f"Product lookup: {attempted} attempted; shared monthly usage {used} (no local cap); {eligible} identifiable pending, {pending-eligible} need clearer model data.",flush=True)
    return {"cache":cache,"attempted":attempted,"pending":pending,"eligible":eligible,"needs_model":pending-eligible,"result":result,"checked_at":stamp}
