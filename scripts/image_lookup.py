"""Best-effort product image metadata. No image downloads or paid searches."""
import concurrent.futures
import datetime as dt
import ipaddress
import json
import re
import socket
import threading
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser

MAX_HTML=2*1024*1024
MAX_PER_RUN=160
WORKERS=12
TIMEOUT=6
HOST_LOCK=threading.Lock()
HOST_SLOTS={}

def https_url(raw,base=""):
    try:
        if not isinstance(raw,str) or len(raw)>4096 or re.search(r"[\x00-\x20\x7f]",raw):return None
        u=urllib.parse.urlsplit(urllib.parse.urljoin(base,raw))
        if u.scheme!="https" or not u.hostname or u.username or u.password or u.port not in (443,None):return None
        host=u.hostname.rstrip(".").lower()
        if "." not in host or host.endswith((".localhost",".local",".internal",".test",".invalid",".onion")):return None
        try:
            if not ipaddress.ip_address(host).is_global:return None
        except ValueError:pass
        return urllib.parse.urlunsplit((u.scheme,u.netloc,u.path,u.query,""))
    except (ValueError,TypeError):return None

def public_target(url):
    clean=https_url(url)
    if not clean:raise ValueError("Unsafe HTTPS URL")
    hostname=urllib.parse.urlsplit(clean).hostname
    addresses=socket.getaddrinfo(hostname,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Non-public address")
    return clean

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections=4
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        public_target(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

class Metadata(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta={}
        self.ld=[]
        self.in_ld=False
        self.buf=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta":
            key=(a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key and a.get("content"):self.meta.setdefault(key,[]).append(a["content"])
        if tag=="script" and (a.get("type") or "").split(";")[0].strip().lower()=="application/ld+json":
            self.in_ld=True;self.buf=[]
    def handle_data(self,data):
        if self.in_ld:self.buf.append(data)
    def handle_endtag(self,tag):
        if tag=="script" and self.in_ld:
            self.ld.append("".join(self.buf));self.in_ld=False;self.buf=[]

def product_nodes(obj):
    if isinstance(obj,list):
        for v in obj:yield from product_nodes(v)
    elif isinstance(obj,dict):
        types=obj.get("@type",[])
        if isinstance(types,str):types=[types]
        if isinstance(types,list) and any(isinstance(t,str) and t.rsplit("/",1)[-1]=="Product" for t in types):
            yield obj
        # Do not use images from unrelated recommendations, reviews or offers.
        for k in ("@graph","mainEntity","mainEntityOfPage"):
            if k in obj:yield from product_nodes(obj[k])

def image_candidates(obj):
    if isinstance(obj,str):yield obj
    elif isinstance(obj,list):
        for v in obj:yield from image_candidates(v)
    elif isinstance(obj,dict):
        for k in ("contentUrl","url","@id"):
            if isinstance(obj.get(k),str):yield obj[k]

def usable_image(raw,base):
    url=https_url(raw,base)
    if not url:return None
    path=urllib.parse.unquote(urllib.parse.urlsplit(url).path).lower()
    if not path or path=="/" or re.search(r"(?:^|[/_.-])(?:logo|favicon|placeholder|no[-_]?image|default[-_]?image|sprite|spinner|blank|tracking|pixel|social[-_]?default)(?:[/_.-]|$)",path):return None
    if re.search(r"\.(?:svg|ico|html?|js|css|pdf)$",path):return None
    return url

def extract_image(html,page_url):
    u=urllib.parse.urlsplit(page_url)
    if u.path in ("","/") or re.search(r"/(?:search|category|collections?|catalog)(?:/|$)",u.path,re.I):return None
    parser=Metadata();parser.feed(html)
    candidates=[]
    products=[]
    for raw in parser.ld:
        try:products.extend(product_nodes(json.loads(raw)))
        except (ValueError,TypeError,RecursionError):continue
    for p in products:
        candidates.extend(image_candidates(p.get("image")))
    title=" ".join(parser.meta.get("og:title",[])).lower()
    if any(v in title for v in ("access denied","just a moment","captcha","page not found","404 not found","not a bot")):return None
    # The original product URL is curated by the catalogue owner; prefer Product
    # structured data, then that page's declared preview image (not arbitrary imgs).
    for k in ("og:image:secure_url","og:image","og:image:url","twitter:image","twitter:image:src","image"):
        candidates.extend(parser.meta.get(k,[]))
    for raw in candidates:
        image=usable_image(raw,page_url)
        if image:return image
    return None

def fetch_image(page):
    page=public_target(page)
    host=urllib.parse.urlsplit(page).hostname
    with HOST_LOCK:slot=HOST_SLOTS.setdefault(host,threading.BoundedSemaphore(2))
    with slot:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),SafeRedirect())
        req=urllib.request.Request(page,headers={"User-Agent":"LELTAR25 Product Preview/1.0","Accept":"text/html,application/xhtml+xml","Accept-Encoding":"identity"})
        start=time.monotonic()
        with opener.open(req,timeout=TIMEOUT) as response:
            final=public_target(response.geturl())
            if response.headers.get_content_type() not in ("text/html","application/xhtml+xml"):return None
            chunks=[];size=0
            while size<MAX_HTML and time.monotonic()-start<TIMEOUT+2:
                chunk=response.read(min(65536,MAX_HTML-size))
                if not chunk:break
                chunks.append(chunk);size+=len(chunk)
            html=b"".join(chunks).decode(response.headers.get_content_charset() or "utf-8",errors="replace")
        image=extract_image(html,final)
        return {"url":image,"source":final} if image else None

def lookup_page(page):
    try:return fetch_image(page)
    except Exception:return None

def age_hours(entry,now):
    try:return (now-dt.datetime.fromisoformat(entry["checked"])).total_seconds()/3600
    except (ValueError,TypeError,KeyError):return float("inf")

# Exact manufacturer model match, verified against the official product page.
VERIFIED_MODELS = {"MAD1100DADK": {"url": "https://web-res.midea.com/content/dam/midea-aem/nl/nl-en/small-domestic-appliance/small-domestic-appliance/air-fryer/mad1100dadk/1-MAD1100DADK-Two-Zone-Air-Fryer-MF-CY110A-Product-Image-Front-pc.png/jcr:content/renditions/1-MAD1100DADK-Two-Zone-Air-Fryer-MF-CY110A-Product-Image-Front-pc.webp", "source": "https://www.midea.com/nl-en/small-appliances/air-fryers/air-fryer-11l.mad1100dadk"}}

VERIFIED_SOURCE_IMAGES = {
  "https://www.bauknecht.de/bauknecht-insel-dunstabzugshaube-dbif-93-lb-x-859991557330/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/166950-800-auto?v=638983617698670000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-insel-dunstabzugshaube-dbif-93-lb-x-859991557330/p",
    "model": "DBIF 93 LB X"
  },
  "https://www.bauknecht.de/bauknecht-induktionskochfeld-bs-3560b-cpne-869991682810/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/261291-800-auto?v=639166320618270000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-induktionskochfeld-bs-3560b-cpne-869991682810/p",
    "model": "BS 3560B CPNE"
  },
  "https://www.bauknecht.de/bauknecht-einbauhaube-dbhbs-64-lm-x-859991557270/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/167110-800-auto?v=638797954127130000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-einbauhaube-dbhbs-64-lm-x-859991557270/p",
    "model": "DBHBS 64 LM X"
  },
  "https://www.bauknecht.de/bauknecht-teilintegrierter-geschirrspueler-60-cm-farbe-edelstahl-bksv1-pam-869991724360/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/257602-800-auto?v=639039845584370000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-teilintegrierter-geschirrspueler-60-cm-farbe-edelstahl-bksv1-pam-869991724360/p",
    "model": "BKSV1 PAM"
  },
  "https://www.bauknecht.de/bauknecht-elektrischer-einbaubackofen-farbe-schwarz-hydrolyse-bbi5s8hm1sk-859991680550/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/254042-800-auto?v=638983618628700000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-elektrischer-einbaubackofen-farbe-schwarz-hydrolyse-bbi5s8hm1sk-859991680550/p",
    "model": "BBI5S8HM1SK"
  },
  "https://www.bauknecht.de/bauknecht-freistehende-kuehl-gefrierkombination-kgdnf-20c-in-859991731790/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/259964-800-auto?v=639075615002600000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-freistehende-kuehl-gefrierkombination-kgdnf-20c-in-859991731790/p",
    "model": "KGDNF 20C IN"
  },
  "https://www.bauknecht.de/bauknecht-freistehende-kuehl-gefrierkombination-nofrost-kdnf-203c-in-859991733350/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/259320-800-auto?v=639008185323930000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-freistehende-kuehl-gefrierkombination-nofrost-kdnf-203c-in-859991733350/p",
    "model": "KDNF 203C IN"
  },
  "https://www.bauknecht.de/bauknecht-toplader-waschmaschine-6-0-kg-wmt-612-b6-859991697130/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/261865-800-auto?v=639202576064430000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-toplader-waschmaschine-6-0-kg-wmt-612-b6-859991697130/p",
    "model": "WMT 612 B6"
  },
  "https://www.bauknecht.de/bauknecht-frontlader-waschmaschine-9-0-kg-b-wm-9a9-bs-869991729610/p": {
    "url": "https://bauknechtde.vtexassets.com/arquivos/ids/257638-800-auto?v=639078204800100000&width=800&height=auto&aspect=true",
    "source": "https://www.bauknecht.de/bauknecht-frontlader-waschmaschine-9-0-kg-b-wm-9a9-bs-869991729610/p",
    "model": "B WM 9A9 BS"
  }
}

def verified_model(row):
    for source in row.get("links",[]):
        entry=VERIFIED_SOURCE_IMAGES.get(source)
        if entry and row.get("model","").upper().startswith("BAUKNECHT "+entry["model"]+","):
            return entry
    model=row.get("model","").upper()
    if re.search(r"\bMIDEA\b",model):
        for code,entry in VERIFIED_MODELS.items():
            if re.search(r"(?<![A-Z0-9])"+re.escape(code)+r"(?![A-Z0-9])",model):return entry
    return None

# Audit exclusions: keep original spreadsheet links intact, but never reuse these
# sources for previews of the specified item.
REJECTED_PREVIEWS = [["12DB-OS, 40CM-80CM","facebook.com"],["G01, 21,6V, BONTATLAN,","mirevaldo.com"],["EC-11-BK","ec-10-"],["IH2306-614","930974/"],["ELECTROLUX EP71UB14DB","vega.am"],["MAKITA DC10WA TÖLTŐ+ BL1013 AKKU","szerszamoutlet.hu"],["SONOFF TRVZB","versatile-thermostat.org"],["VOV VCF-5757EF-INOX","vcf5757ef-w"],["KBS-52143","youtube.com"],["FG2305ULB","fccid.io"],["II6292-006","instagram.com"],["DC0774-107","pinterest.com"]]
def reject_preview(row,source="",image=""):
    label=(row.get("title","")+" "+row.get("model","")).casefold()
    combined=(str(source)+" "+str(image)).casefold()
    if any(token in combined for token in ("facebook.com/","instagram.com/","youtube.com/","pinterest.com/","opengraph-image","/user-manual/")):return True
    return any(model.casefold() in label and fragment.casefold() in combined for model,fragment in REJECTED_PREVIEWS)

def sources(row,shoe_cache):
    links=list(row.get("links",[]))
    if row.get("lookup_url"):links.append(row["lookup_url"])
    if row.get("cat")=="Cipők":
        sku=re.sub(r"[^a-z0-9]","",row.get("title","").lower())
        known=shoe_cache.get(sku,{})
        if known.get("model") and known.get("url"):links.append(known["url"])
    return list(dict.fromkeys(u for raw in links if (u:=https_url(raw)) and not reject_preview(row,u)))[:4]

def enrich_images(items,previous,shoe_state,now,fetch=lookup_page,limit=MAX_PER_RUN):
    old=previous.get("image_lookup",{}).get("cache",{})
    shoe_cache=shoe_state.get("cache",{})
    stamp=now.isoformat(timespec="seconds")
    row_sources=[sources(row,shoe_cache) for row in items]
    needed=list(dict.fromkeys(u for urls in row_sources for u in urls))
    cache={u:old[u] for u in needed if isinstance(old.get(u),dict)}
    # Retry misses after a day, refresh known previews every two weeks.
    tasks=[u for u in needed if u not in cache or age_hours(cache[u],now)>=(336 if cache[u].get("url") else 24)]
    tasks.sort(key=lambda u:(bool(cache.get(u,{}).get("url")),u in cache))
    tasks=tasks[:limit]
    if tasks:
        def safe_fetch(u):
            try:return fetch(u)
            except Exception:return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
            for u,result in zip(tasks,pool.map(safe_fetch,tasks)):
                prior=cache.get(u,{})
                if isinstance(result,dict) and usable_image(result.get("url"),u):
                    cache[u]={"url":result["url"],"source":https_url(result.get("source")) or u,"checked":stamp}
                elif prior.get("url"):
                    cache[u]={**prior,"checked":stamp}
                else:cache[u]={"checked":stamp}
    found=0
    for row,urls in zip(items,row_sources):
        row.pop("image_url",None);row.pop("image_source",None)
        verified=verified_model(row)
        if verified:
            row["image_url"]=verified["url"];row["image_source"]=verified["source"];found+=1;continue
        for u in urls:
            entry=cache.get(u,{})
            image=usable_image(entry.get("url"),u)
            if image and not reject_preview(row,entry.get("source") or u,image):
                row["image_url"]=image;row["image_source"]=https_url(entry.get("source")) or u;found+=1;break
    print(f"Product previews: {found}/{len(items)}; {len(tasks)} source pages checked; no extra API credits.",flush=True)
    return {"cache":cache,"found":found,"total":len(items),"attempted":len(tasks),"checked_at":stamp}
