// Leltar Smart Image Engine. No external API or AI key.
// Only supported public product sites and verified image hosts are contacted.
import * as cheerio from "npm:cheerio@1.0.0";
import robotsParser from "npm:robots-parser@3.0.1";
import {imageSize} from "npm:image-size@2.0.2";
const base=Deno.env.get("SUPABASE_URL")!,key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const dbHeaders={apikey:key,Authorization:"Bearer "+key,"Content-Type":"application/json"};
const bot="Leltar25ImageBot";
const pageDomains="sportshowroom.hu bbbranded.com sneakshero.com greatcallathletics.com footshop.eu cerva.com propom.hu vovelectro.sk runstar.com electrolux.cz electrolux.sk electrolux.pl electrolux.ro tagdip.pl hintaseuranta.fi haku.tuotetieto.fi konyhagepmarkabolt.hu 11teamsports.hu allegro.hu arukereso.hu vevor.com grx.hu hldirect.co interlook.eu joom.com kaldiker.hu mawaa.de mirevaldo.com ortorex.hu berlingerhaus.com skstore.eu sportano.hu thesolesupplier.co.uk top4running.hu top4sport.hu vivax.com vivosun.com vovtrade.com warsawsneakerstore.com alarmkucko.hu alza.hu amazon.co.uk amazon.com amazon.com.be amazon.de amazon.ie amazon.it amazon.sg bauknecht.de bauknecht.ch beko.com conrad.hu deschouwwitgoed.nl desertcart.hu emag.hu euronics.de exclusivepen.eu footshop.hu fruugo.hu hevesimuszaki.hu maxx-world.de mediamarkt.at mediamarkt.de mediamarkt.hu medimax.de nextdirect.com otto.de profiprotekt.hu se.com sportinn.com.tr thestreets.hu vinted.hu xupe.hu moebelplus.de bosch-home.com siemens-home.bsh-group.com geizhals.de bosch-home.at bosch-home.pl bosch-home.ro bosch-home.bg geizhals.at idealo.de diomi.hu butoraid.hu diablochairs.com biano.hu lampak.hu electrolux.hu electrolux.de electrolux.co.uk euronics.hu siemens-home.bsh-group.com nike.com adidas.com".split(" ");
const imageHosts="images.morele.net images.hintaseuranta.fi 48y9ftle.cdn.imgeng.in asset.conrad.com assets.mmsrg.com atmultibrand.vtexassets.com bakistore.hu bancros-products-images.s3.eu-north-1.amazonaws.com bauknechtde.vteximg.com.br bauknechtde.vtexassets.com bucket-berlinger.appforge.hu cdn.electronicpartner.io cdn.expert.de cdn.shopify.com cdn.sneakshero.com cdn.xupe.hu digitalassets-cdn.thron.com download.se.com files.refurbed.com grailify.com greatcallathletics.com gzhls.at image.goat.com image.next.vivosun.com imagedelivery.net images2.wagcdn.com img.moebelplus.de karnam.store kobra.odkarla.cz m.media-amazon.com media.s-bol.com media3.bsh-group.com protekt.cdn.shoprenter.hu res.cloudinary.com samus.ro sonoff.tech static.ftshp.digital static.nike.com static.shiekh.com statics.whentocop.fr web-res.midea.com www.alarmkucko.hu www.bbbranded.com www.buzzsneakers.hu www.bzronline.com www.eurotech.ee www.executivepensdirect.com www.jdsports.hu www.nike.qa www.parrotuncle.co.uk www.shoppingfever.de www.snipesusa.com www.sportvision.bg www.usatobusiness.it i.otto.de images.otto.de img.alza.cz img.alza.hu media3.bosch-home.com media3.siemens-home.bsh-group.com sitefleet.banhidaycdn.hu electrolux-ui-kit.imgix.net electrolux-medialibrary.imgix.net www.electrolux.hu media.electrolux.com resource.electrolux.com".split(" ");
// Only project-admin configured hostnames extend the network allowlist, never arbitrary search results.
const extraHosts=(name:string)=>(Deno.env.get(name)||"").toLowerCase().split(/[\s,]+/).filter(h=>/^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}$/.test(h)&&!/\.(?:local|internal|localhost|test|invalid)$/.test(h));
pageDomains.push(...extraHosts("LELTAR25_SEARCH_PAGE_HOSTS"));
imageHosts.push(...extraHosts("LELTAR25_SEARCH_IMAGE_HOSTS"));
// Trust only the application's own content-addressed image objects, not arbitrary project URLs.
function ownPhoto(raw:unknown){try{const u=new URL(String(raw));return u.origin===new URL(base).origin&&/^\/storage\/v1\/object\/public\/leltar25-photos\/smart-engine\/[a-f0-9]{64}\.(?:jpg|png|webp)$/.test(u.pathname)&&!u.search&&!u.hash&&!u.username&&!u.password?u:null;}catch{return null;}}
function allowed(raw:string,kind:"page"|"image",relative?:string):URL|null{
 try{const u=new URL(raw,relative);if(u.protocol!=="https:"||u.port||u.username||u.password||u.href.length>2500)return null;
 if(kind==="image"&&ownPhoto(u.href))return u;
 const h=u.hostname.toLowerCase(),page=pageDomains.some(d=>h===d||h==="www."+d||(["arukereso.hu","vevor.com","berlingerhaus.com"].includes(d)&&h.endsWith("."+d)));
 if(!page&&!(kind==="image"&&imageHosts.includes(h)))return null;u.hash="";return u;}catch{return null;}
}
async function request(u:URL,kind:"page"|"image",limit:number,robots=false){
 let current=u;
 for(let i=0;i<4;i++){const r=await fetch(current,{redirect:"manual",signal:AbortSignal.timeout(6000),headers:{"User-Agent":bot,Accept:robots?"text/plain,*/*;q=0.1":kind==="image"?"image/jpeg,image/png,image/webp,image/gif":"text/html,application/xhtml+xml,application/xml,text/xml,text/plain"}});
 if(r.status>=300&&r.status<400){const next=allowed(r.headers.get("location")||"",kind,current.href);await r.body?.cancel();if(!next||(!robots&&!(await permitted(next,kind))))return null;current=next;continue;}
 if(!r.ok||!r.body||Number(r.headers.get("content-length")||0)>limit){await r.body?.cancel();return {status:r.status,url:current,bytes:null,type:""};}
 const reader=r.body.getReader(),parts:Uint8Array[]=[];let size=0;
 try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>limit){await reader.cancel();return null;}parts.push(value);}}finally{reader.releaseLock();}
 const bytes=new Uint8Array(size);let offset=0;for(const p of parts){bytes.set(p,offset);offset+=p.length;}
 return {status:r.status,url:current,bytes,type:r.headers.get("content-type")||""};
 }return null;
}
const robotCache=new Map<string,Promise<any>>();
const robotTimes=new Map<string,number>();
async function permitted(u:URL,kind:"page"|"image"){
 if(kind==="image"&&ownPhoto(u.href))return true;
 if(!robotCache.has(u.origin)||Date.now()-(robotTimes.get(u.origin)||0)>300000){robotTimes.set(u.origin,Date.now());robotCache.set(u.origin,(async()=>{try{const url=new URL("/robots.txt",u.origin);const r=await request(url,kind,256000,true);if(r?.status===404||r?.status===410)return true;if(!r?.bytes)return false;return robotsParser(url.href,new TextDecoder().decode(r.bytes));}catch{return false;}})());}
 const rule=await robotCache.get(u.origin);return rule===true||(rule!==false&&rule.isAllowed(u.href,bot)!==false);
}
async function get(raw:string,kind:"page"|"image",relative?:string,trace?:string[]){
 try{const u=allowed(raw,kind,relative);if(!u){trace?.push("source not approved");return null;}
 if(!await permitted(u,kind)){trace?.push("source robots unavailable or disallowed: "+u.hostname);return null;}
 const r=await request(u,kind,kind==="page"?2000000:5000000);
 if(!r)trace?.push("source response unusable: "+u.hostname);
 else if([403,429,503].includes(r.status))trace?.push("source temporarily unavailable: "+u.hostname+" HTTP "+r.status);
 return r;}catch{try{trace?.push("source connection failed: "+new URL(raw,relative).hostname)}catch{}return null;}
}
const norm=(s:unknown)=>String(s??"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]/g,"");
// Extract a distinctive model code without discarding explicitly named colour variants.
function ean13(value:unknown){
 const s=String(value??"").trim();
 return /^\d{13}$/.test(s)&&!/^(\d)\1+$/.test(s)&&[...s].reduce((n,c,i)=>n+Number(c)*(i%2?3:1),0)%10===0?s:"";
}
function modelCode(raw:string){
 const parts=raw.trim().split(/\s+/),brand=parts[0]||"";
 if(parts.length<2||!/^[a-z][a-z0-9-]{2,30}$/i.test(brand))return null;
 const colors=raw.normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().match(/\b(?:feher|szurke|fekete|piros|kek|zold|bezs|rozsaszin|white|grey|gray|black|red|blue|green|beige|pink)\b/g)||[];
 // Avoid dimension, power and capacity tokens; require a mixed letter/digit model identifier.
 const candidates=parts.slice(1).map(t=>t.replace(/^[^a-z0-9]+|[^a-z0-9]+$/gi,"")).filter(t=>/^[a-z0-9][a-z0-9/-]{5,29}$/i.test(t)&&/[a-z].*[a-z]/i.test(t)&&/\d/.test(t)&&!(/^\d+(?:cm|mm|kg|mah|wh|w|v|hz|gb|tb|liter)$/i.test(t))&&!/^(?:\d+[a-z]{1,3}|[a-z]{1,2}\d{1,2})$/i.test(t));
 const code=candidates[0];return code?{brand,code,colors:[...new Set(colors)]}:null;
}
function footwear(raw:string){
 const m=/^cerva\s+([a-z0-9-]{4,24})\s+mf\s+esd\s+(s[123](?:ps|pl|p)?)\s+(?:src\s+)?(?:sandal|szandál|szandal)$/i.exec(raw);
 return m?{family:m[1].toLowerCase(),rating:m[2].toLowerCase()}:null;
}
function standalone(name:string,raw:string){
 const key=norm(raw.replace(/^bauknecht\s+/i,""));
 return key.length>=5&&/\d/.test(key)&&/^bauknecht\b/i.test(name)&&norm(name).endsWith(key)&&
   matches(key,[name])&&!/(?:\+|zubehör|ersatzteil|set\b|bundle|kit\b|gasket|assy\b|for\s|für\s)/i.test(name);
}
function article(raw:string){
 const m=raw.toUpperCase().match(/(?:^|[^A-Z0-9])([A-Z]{2}\d{4})[- ](\d{3})(?=$|[^A-Z0-9])/);
 return m?m[1]+"-"+m[2]:"";
}
function linkedEAN(p:any){
 const explicit=ean13(p.ean||p.gtin13||p.barcode);
 if(explicit)return explicit;
 const codes=new Set<string>();
 for(const v of [p.title,p.model].join(" ").match(/\d+/g)||[])if(ean13(v))codes.add(v);
 if(codes.size)return codes.size===1?[...codes][0]:"";
 for(const link of Array.isArray(p.links)?p.links:[]){
   const u=allowed(link,"page");if(!u)continue;
   for(const v of u.pathname.match(/\d+/g)||[])if(ean13(v))codes.add(v);
 }
 return codes.size===1?[...codes][0]:"";
}
function identity(p:any){
 const number=linkedEAN(p);
 const clean=(v:unknown)=>String(v||"").replace(/(?:\b(?:ean(?:-?13)?|gtin|vonalkód)\s*[:#-]?\s*)?\b\d{13}\b/gi,m=>number&&m.endsWith(number)?" ":m).replace(/\s+/g," ").trim();
 const title=clean(p.title), model=clean(p.model).split(",")[0].trim();
 // A shoe article number is more discriminating than a product-family name.
 const sku=/^[A-Z0-9]{3,12}[-/ ][A-Z0-9]{2,6}$/i.test(title)&&/\d/.test(title)&&/[a-z]/i.test(title);
 const code=article(title)||article(model);
 if(code&&(/nike/i.test(title+" "+model)||title.toUpperCase()===code))return {raw:code,id:norm(code)};
 let raw=sku?title:model||title;
 // Retain safety classifications that follow a comma in the model field.
 const full=String(p.model||title).replace(/[,;]+/g," ").replace(/\s+/g," ").trim();
 if(footwear(full))raw=full;
 // Preserve the full code while removing a separately advertised series number.
 const input=raw.replace(/[®™,:;()]/g," ").replace(/[‐‑–—]/g,"-").replace(/\s+/g," ").trim();
 const known=input.match(/\b(electrolux|bosch|siemens|samsung|philips|lg|whirlpool|beko|aeg|xiaomi|sony|dyson|tefal|rowenta|runstar|bauknecht|hisense|lenovo|makita|foting|vov)\b/i);
 if(known){
   const ordered=known[0]+" "+input.replace(known[0],"").trim();
   const info=modelCode(ordered);
   if(info)raw=ordered.replace(/\b(?:ultimate|series|serie|sorozat)\s+\d{1,4}\b/gi," ").replace(/\s+/g," ").trim();
 }
 const id=norm(raw);
 if(number&&(!modelCode(raw)&&(!leadingModel(raw)||/^\d+\s+in\b/i.test(raw))))return {raw:number,id:number};
 const namedModel=/^[a-z][a-z0-9]{2,}\s+[a-z]{1,12}-[a-z]{2,20}\b/i.test(raw);
 return id.length>=5&&(/[0-9]/.test(id)||namedModel)&&/[a-z]/i.test(raw)&&!/^(?:\d+\s*(?:in|az|db|cm|mm|w|l|liter|x)\b)/i.test(raw)?{raw,id}:null;
}
function matches(id:string,values:unknown[]){return values.some(v=>{const words=String(v??"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().match(/[a-z0-9]+/g)||[];for(let i=0;i<words.length;i++){let joined="";for(let j=i;j<words.length&&joined.length<id.length;j++){joined+=words[j];if(joined===id)return true;}}return false;});}
function namedParts(raw:string){const m=/^(diablo)\s+(v-[a-z]+)\b/i.exec(raw.trim());if(!m)return null;const colors=String(raw).normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().match(/\b(?:feher|szurke|fekete|piros|kek|zold|bezs|rozsaszin)\b/g)||[];return colors.length?{brand:m[1],model:m[2],colors:[...new Set(colors)]}:null;}
function namedVariantMatch(raw:string,values:unknown[]){const p=namedParts(raw);if(!p)return false;return values.some(v=>{const words=String(v??"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().match(/[a-z0-9]+/g)||[];const colors=words.filter(x=>["feher","szurke","fekete","piros","kek","zold","bezs","rozsaszin"].includes(x));return matches(norm(p.brand),[v])&&matches(norm(p.model),[v])&&p.colors.every(c=>colors.includes(c))&&colors.every(c=>p.colors.includes(c));});}
// Descriptive titles retain model, material, dimensions and variant words; ignore only grammatical filler.
function wordsOf(s:unknown){return String(s??"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().match(/[a-z0-9]+/g)||[];}
const filler=new Set(["a","az","es","with","for","hossza","hossz","pengehossz","penge","markolat","nyel","bol","keszult","cm","mm","inch"]);
function descriptiveTokens(raw:string){return [...new Set(wordsOf(raw).filter(t=>!filler.has(t)))];}
function descriptiveMatch(raw:string,values:unknown[]){
 const required=descriptiveTokens(raw);if(required.length<6||!required.some(t=>/^\d+$/.test(t)))return false;
 return values.some(v=>{const tokens=wordsOf(v);if(tokens.length>required.length+18)return false;
 if(!required.every(t=>tokens.includes(t)))return false;
 if(tokens.some(t=>["szett","keszlet","bundle","set","csomag"].includes(t)&&!required.includes(t)))return false;
 return true;});
}
function leadingModel(raw:string){
 const token=raw.trim().split(/\s+/)[0]?.replace(/[,.:]+$/,"")||"";
 return /^(?=.*[a-z].*[a-z])(?=.*\d.*\d)[a-z0-9][a-z0-9/-]{6,29}$/i.test(token)&&!/^(?:\d+(?:cm|mm|kg|mah|hz|gb|tb)|\d+x\d+)/i.test(token)?token:"";
}
function searchTerms(raw:string){
 const extracted=modelCode(raw);
 const tokens=descriptiveTokens(raw),parts=raw.trim().split(/\s+/),compact=tokens.slice(0,8).join(" ");
 const code=parts.length<=5&&parts.slice(1).some(t=>/\d/.test(t))?parts.slice(1).join(" "):parts.find((t,i)=>i>0&&/^[a-z0-9][a-z0-9/-]{3,30}$/i.test(t)&&/[a-z]/i.test(t)&&/\d/.test(t));
 const core=code?parts[0]+" "+code:tokens.slice(0,4).join(" ");
 const firstCode=leadingModel(raw);
 const translations:Record<string,string[]>={porszivo:["vacuum cleaner","Staubsauger","odkurzacz"],takaritogep:["wet dry vacuum","Nass Trockensauger","odkurzacz"],kenyerpirito:["toaster","Toaster","toster"],szemelymerleg:["smart scale","Personenwaage","waga"],mosogep:["washing machine","Waschmaschine","pralka"],tukor:["mirror","Spiegel","lustro"]};
 const category=tokens.find(x=>translations[x]),key=extracted?.code||firstCode;
 const localized=key&&category?translations[category].map(t=>key+" "+t):[];
 const seen=new Set<string>();return [firstCode,extracted?extracted.brand+" "+extracted.code:raw,extracted?.code||code||"",...localized,raw,compact,core].map(t=>t.trim()).filter(t=>{const k=t.toLowerCase();if(t.length<5||seen.has(k))return false;seen.add(k);return true;});
}
function productMatch(id:string,raw:string,values:unknown[],brandFields:unknown[]=[]){
 const shoe=footwear(raw);
 if(shoe){
   if(!matches("cerva",[...values,...brandFields]))return false;
   return values.some(v=>{
     const tokens=wordsOf(v);
     return [shoe.family,"mf","esd",shoe.rating].every(t=>tokens.includes(t))&&
      tokens.some(t=>/^(sandal|sandals|szandal|sandale|sandaly|sandalen)$/.test(t))&&
      !tokens.some(t=>/^s[123](ps|pl|p)?$/.test(t)&&t!==shoe.rating);
   });
 }
 if(namedParts(raw))return namedVariantMatch(raw,values);
 if(matches(id,values))return true;
 if(descriptiveMatch(raw,values))return true;
 const first=leadingModel(raw);
 if(first&&matches(norm(first),values)){
   const tail=descriptiveTokens(raw.slice(first.length));
   if(tail.length&&tail.every(t=>["okos","szemelymerleg","merleg","kenyerpirito","porszivo","mosogep","hutoszekreny","mikrohullamu","suto","televizio","monitor","telefon"].includes(t)))return true;
 }
 const extracted=modelCode(raw);
 if(extracted&&!raw.trim().split(/\s+/).slice(1).some(t=>t!==extracted.code&&(/\d/.test(t)||/^(pro|max|plus|mini|ultra|lite|xl|xs|se|v|ii|iii)$/i.test(t)))){
 const {brand,code,colors}=extracted;
 const sameBrand=matches(norm(brand),[...values,...brandFields]);
 const sameCode=matches(norm(code),values);
 const colorAliases:Record<string,string>={feher:"white",szurke:"grey",gray:"grey",fekete:"black",piros:"red",kek:"blue",zold:"green",bezs:"beige",rozsaszin:"pink"};
 const canon=(c:string)=>colorAliases[c]||c;
 const seen=wordsOf(values.join(" ")).filter(w=>["feher","szurke","fekete","piros","kek","zold","bezs","rozsaszin","white","grey","gray","black","red","blue","green","beige","pink"].includes(w)).map(canon);
 if(sameBrand&&sameCode&&colors.every(c=>seen.includes(canon(c)))&&(!colors.length||seen.every(c=>colors.map(canon).includes(c))))return true;
 }
 const words=raw.trim().split(/\s+/),brand=words.shift()||"",code=norm(words.join(" "));
 // Split brand and full model only if the latter is a distinctive identifier.
 return /^[a-z][a-z0-9-]{2,}$/i.test(brand)&&code.length>=5&&/\d/.test(code)&&/[a-z]/i.test(code)&&matches(code,values)&&matches(norm(brand),[...values,...brandFields]);
}
function images(v:any):string[]{if(typeof v==="string")return [v];if(Array.isArray(v))return v.flatMap(images);if(v&&typeof v==="object")return images(v.contentUrl||v.url||v["@id"]);return [];}
function products(v:any,depth=0):any[]{if(!v||typeof v!=="object"||depth>12)return [];if(Array.isArray(v))return v.flatMap(x=>products(x,depth+1));const t=Array.isArray(v["@type"])?v["@type"]:[v["@type"]];const own=t.some((x:any)=>String(x).split("/").pop()==="Product")?[v]:[];return own.concat(products(v["@graph"],depth+1),products(v.mainEntity,depth+1));}
function photoCandidate(raw:string,relative:string){
 const u=allowed(raw,"image",relative);if(!u)return null;
 let path=u.pathname;try{path=decodeURIComponent(path)}catch{}
 if(u.hostname==="tagdip.pl"&&path.startsWith("/og/"))return null;
 const name=path.normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase();
 if(/(?:^|[^a-z0-9])(?:logo|fallback|placeholder|no[-_]?image|sprite|favicon|banner|payment|loading|transparent|energy[-_]?label|energielabel|energielabels|datenblatt|data[-_ ]?sheet|specification|specs|manual|instruction[s]?|bedienungsanleitung|anleitung|technische[-_ ]?daten|produktdatenblatt|produktinformation|termekadatlap|adatlap|utmutato|meretrajz|masszeichnung|diagram|technical[-_ ]?drawing|certificate|zertifikat|infographic|infografik|dimensions)(?:[^a-z0-9]|$)/i.test(name))return null;
 return u;
}
async function validImage(raw:string,relative:string){
 const u=photoCandidate(raw,relative);if(!u)return null;
 const r=await get(u.href,"image");if(!r?.bytes||!/^image\/(jpeg|png|webp|gif|avif)\b/i.test(r.type))return null;
 try{const d=imageSize(r.bytes),w=d.width||0,h=d.height||0;if(w<250||h<250||Math.max(w,h)/Math.min(w,h)>3.5)return null;return {url:r.url.href,width:w,height:h};}catch{return null;}
}
async function fromPage(url:string,id:string,trace:string[]=[],raw=""){const r=await get(url,"page",undefined,trace);if(!r?.bytes||!r.type.includes("html")){trace.push("page unavailable: "+(allowed(url,"page")?.hostname||"unsupported")+(r?" HTTP "+r.status:""));return null;}const $=cheerio.load(new TextDecoder().decode(r.bytes));
 const candidates:string[]=[];
 const gtins=new Set<string>();
 const linkedImages:string[]=[];
 $("script[type='application/ld+json']").each((_i,el)=>{try{for(const p of products(JSON.parse($(el).text()))){if((ean13(id)&&ean13(p.gtin13||p.gtin)===id)||productMatch(id,raw,[p.name,p.mpn,p.sku,p.model,p.productID,String(p.brand?.name||p.brand||'')+' '+String(p.name||'')],[p.brand?.name||p.brand,p.manufacturer?.name])){
   const ean=ean13(p.gtin13||p.gtin);
   if(ean){gtins.add(ean);if(ean===id)linkedImages.push(...images(p.image));}
   candidates.push(...images(p.image));
 }}}catch{}});

 const title=$("meta[property='og:title']").attr("content")||$("title").text();
 const heading=$("h1").first().text(),ogType=$("meta[property='og:type']").attr("content")||"";
 const canonical=$("link[rel='canonical']").attr("href")||r.url.href;
 let slug="";try{slug=decodeURIComponent(new URL(canonical,r.url.href).pathname)}catch{}
 const hasProduct=$("[itemtype*='schema.org/Product']").length>0||ogType.toLowerCase().includes("product")||$("meta[property='product:price:amount']").length>0;
 // Never accept a generic search-results page or a category banner.
 const brandFields=[$("meta[property='og:site_name']").attr("content"),$("meta[property='product:brand']").attr("content"),$("[itemprop='brand']").first().text(),r.url.hostname.split(".").join(" ")];
 const specs:string[]=[];
 $("tr").each((_i,row)=>{
    const cells=$(row).children("th,td");
    if(cells.length!==2)return;
    const label=wordsOf(cells.first().text()).join(" ");
    if(/^(?:model|model number|item model number|modellnummer|modell|cikkszam|gyartoi cikkszam|tipusszam|sku|mpn|style code)$/.test(label))specs.push(cells.last().text().trim());
 });
 const bySpec=hasProduct&&specs.length>0&&specs.length<=3&&productMatch(id,raw,specs,[...brandFields,title,heading]);
 const style=article(raw);
 const byStyle=!!style&&r.url.hostname==="sportshowroom.hu"&&matches("nike",[title,heading])&&
   norm(slug).endsWith(norm(style))&&matches(norm(style),[r.url.pathname])&&matches(norm(style),[$("body").text()]);
 const primaryMatch=byStyle||bySpec||productMatch(id,raw,[title,heading,$("title").text()],brandFields);
 if(/^bauknecht\s/i.test(raw)&&/(?:\+|zubehör|ersatzteil|ofenset\b|bundle|gasket|assy\b)/i.test(heading||title))return null;
 const pagePath=new URL(r.url.href).pathname.toLowerCase();
 const listing=/(?:^|\/)(?:search|suche|kereses|categorysearch\.php|collections)(?:\/|$)/.test(pagePath);

 if(!listing&&hasProduct){
   const micro=new Set<string>();
   $("meta[property='product:ean'],meta[property='product:gtin'],[itemprop='gtin13'],[itemprop='gtin']").each((_i,el)=>{
     const x=$(el),v=ean13(x.attr("content")||x.attr("value")||x.text());if(v)micro.add(v);
   });
   if(micro.size===1&&(primaryMatch||micro.has(id))&&$("[itemtype$='/Product']").length<=1)gtins.add([...micro][0]);
 }
 if(gtins.size>1){trace.push("multiple GTINs: manual review");return null;}
 if(gtins.size===1)trace.push("matched EAN: "+[...gtins][0]);
 if(ean13(id)&&!gtins.has(id))return null;
 if(listing&&ean13(id)&&!linkedImages.length)return null;
 if(linkedImages.length)candidates.splice(0,candidates.length,...linkedImages);
 if((primaryMatch||gtins.has(id))&&!listing&&(hasProduct||heading.trim())&&!linkedImages.length){
   for(const selector of ["meta[property='og:image:secure_url']","meta[property='og:image']","meta[name='twitter:image']","link[rel='image_src']"]){const v=$(selector).attr("content")||$(selector).attr("href");if(v)candidates.push(v);}
   $("[itemprop='image'],img[data-main-image],img#landingImage,img#main-image").each((_i,el)=>{const a=$(el);const v=a.attr("content")||a.attr("data-src")||a.attr("src");if(v)candidates.push(v);});
 }
 // A gallery image bearing the exact model identifier is independently useful.
 if(primaryMatch&&!listing)$("a[href]").each((_i,el)=>{
   const a=$(el),v=a.attr("href");
   if(v&&/\.(?:jpe?g|webp|png)(?:\?|$)/i.test(v)&&a.find("img").length&&productMatch(id,raw,[a.find("img").attr("alt"),v],brandFields))candidates.push(v);
 });
 if(primaryMatch&&!listing)$("img").each((_i,el)=>{const a=$(el);const v=a.attr("data-src")||a.attr("src")||a.attr("data-lazy-src");if(v&&productMatch(id,raw,[a.attr("alt"),v],brandFields))candidates.push(v);});
 trace.push("page "+r.url.hostname+": "+candidates.length+" image candidates");
 const rejected=new Set<string>();
 for(const v of candidates){try{const u=new URL(v,r.url.href);if(!allowed(u.href,"image"))rejected.add(u.hostname);}catch{}}
 if(rejected.size)trace.push("unsupported image hosts: "+[...rejected].slice(0,4).join(", "));
 const unique=[...new Set(candidates)].filter(v=>typeof v==="string"&&photoCandidate(v,r.url.href)).slice(0,16);
 // Prefer an image URL with the exact code, then structured/gallery order.
 const ranked=unique.map((v,i)=>({v,i,match:productMatch(id,raw,[v],brandFields)||matches(id,[v])})).sort((a,b)=>Number(b.match)-Number(a.match)||a.i-b.i).slice(0,4);
 trace.push("candidate image hosts: "+ranked.map(c=>{try{return new URL(c.v,r.url.href).hostname}catch{return "invalid"}}).join(", "));
 const good=await Promise.all(ranked.map(async c=>({...c,image:await validImage(c.v,r.url.href)})));
 const best=good.filter(c=>c.image).sort((a,b)=>Number(b.match)-Number(a.match)||Math.min(1200,Math.min(b.image!.width,b.image!.height))-Math.min(1200,Math.min(a.image!.width,a.image!.height))||a.i-b.i)[0];
 if(best?.image)return {...(gtins.size===1?{image_ean:[...gtins][0]}:{}),image_url:best.image.url,image_source:r.url.href,image_confidence:"exact",image_method:"smart-engine",image_width:best.image.width,image_height:best.image.height,image_score:best.match||byStyle||(ean13(id)&&gtins.size===1&&gtins.has(id))?98:90};
 return null;
}
function slugPages(raw:string){
 const slug=raw.normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
 if(slug.length<8||slug.length>140)return [];
 return ["https://www.diomi.hu/"+slug+"/","https://butoraid.hu/arak/"+slug];
}
function manufacturerPages(raw:string){
 const codeInfo=modelCode(raw);
 if(codeInfo&&norm(codeInfo.brand)==="vov"&&/^vgh[0-9-]+gl[a-z]+$/i.test(codeInfo.code))return ["https://vovelectro.sk/produkt/vov-plynova-varna-doska-"+codeInfo.code.toLowerCase()];
 if(codeInfo&&codeInfo.brand.toLowerCase()==="electrolux"){
 const code=encodeURIComponent(codeInfo.code.toLowerCase()),origin="https://www.electrolux.hu";
 if(/^e\d+t\d/i.test(codeInfo.code)){
   return ["https://www.konyhagepmarkabolt.hu/vasarlas/electrolux/kisgepek/kenyerpiritok/electrolux-"+code,
     origin+"/kitchen/small-kitchen-appliances/toasters/toaster/"+code+"/"];
 }
 if(/^ew8\d/i.test(codeInfo.code)){
   const path="/vacuums-home-comfort/vacuum-cleaners/wet--dry-cordless-cleaner/wet--dry-cordless-cleaner/"+code+"/";
   return ["hu","cz","sk","pl","ro"].map(cc=>"https://www.electrolux."+cc+path);
 }
 const paths=/^(ep|es|ew|ef|pq|pd|pi|eu)/i.test(codeInfo.code)?[
 "/vacuums-home-comfort/vacuum-cleaners/stick-vacuum-cleaners/cordless-sticks/",
 "/vacuums-home-comfort/vacuum-cleaners/vacuum-cleaners/bagless-vacuum-cleaner/",
 "/vacuums-home-comfort/vacuum-cleaners/vacuum-cleaners/vacuum-cleaner/"]:[];
 return paths.map(p=>origin+p+code+"/");
 }
 const m=/^(bosch|siemens)\s+([a-z0-9][a-z0-9/-]{4,24})$/i.exec(raw.trim());if(!m)return [];
 const brand=m[1].toLowerCase(),code=encodeURIComponent(m[2].toUpperCase());
 if(brand==="bosch"){
 const out=["https://www.bosch-home.com/hu/hu/mkt-product/"+code,"https://www.bosch-home.com/ne/en/mkt-product/"+code,"https://www.bosch-home.com/za/en/product/"+code];
 if(/^MUM/i.test(m[2]))out.unshift("https://www.bosch-home.com/hu/hu/mkt-product/konyhai-robotgepek/mum-konyhai-robotgepek/mum-5-robotgepek/"+code);
 return out;
 }
 return ["https://www.siemens-home.bsh-group.com/de/de/product/"+code];
}
function unavailableHosts(previous:string[]){
 const hosts=new Set<string>();for(const t of previous){
 const failed=/^(?:sitemap status: (?:403|404|429|5\d\d) |(?:page|search) unavailable: )([a-z0-9.-]+)(?: |$)/i.exec(t);
 if(failed)hosts.add(failed[1].toLowerCase());
 const m=/^source (?:robots unavailable or disallowed|connection failed|temporarily unavailable|response unusable): ([a-z0-9.-]+)(?: |$)/i.exec(t);if(m)hosts.add(m[1].toLowerCase());}return hosts;
}
function searchPlans(raw:string,links:string[],attempt=0,previous:string[]=[]){
 const terms=searchTerms(raw),term=terms[attempt%Math.max(1,terms.length)]||raw,q=encodeURIComponent(term),out:string[]=[];
 const add=(url:string)=>{const u=allowed(url,"page");if(u&&!out.includes(u.href))out.push(u.href);};
 const named=namedParts(raw),tokens=wordsOf(raw),brand=tokens[0];
 if(named){add("https://diablochairs.com/hu/irodai-szekek/"+named.brand.toLowerCase()+"-"+named.model.toLowerCase());add("https://diablochairs.com/hu/ergonomikus-szekek");}
 if(tokens.some(t=>["damaszkuszi","séfkes","sefkes","kes","konyhai"].includes(t))){if(brand)add("https://www.lampak.hu/konyhai-eszkozok/?filter=on&par=gyarto%7C"+encodeURIComponent(brand)+"&sProd=1");if(tokens.includes("damaszkuszi"))add("https://www.lampak.hu/damaszkuszi/?sort=low");}
 for(const link of links){
 const u=allowed(link,"page");if(!u)continue;
 if(["mawaa.de","vovtrade.com"].includes(u.hostname)||u.pathname.startsWith("/products/"))add(u.origin+"/search?q="+q+"&type=product");
 if(u.hostname==="grx.hu"||u.pathname.startsWith("/shop/")||u.pathname.startsWith("/produkt/"))add(u.origin+"/?s="+q+"&post_type=product");
 }
 if(brand==="electrolux")add("https://www.electrolux.hu/search/?q="+q);
 const generic=[
 "https://euronics.hu/kereses?q="+q,
 "https://grx.hu/?s="+q+"&post_type=product",
 "https://geizhals.de/?fs="+q,
 "https://www.idealo.de/preisvergleich/MainSearchProductCategory.html?q="+q,
 "https://www.alza.hu/search.htm?exps="+q,
 "https://www.arukereso.hu/CategorySearch.php?st="+q,
 "https://www.conrad.hu/hu/search.html?search="+q,
 "https://www.emag.hu/search/"+q];
 if(article(raw)){
   for(const origin of ["https://www.bbbranded.com","https://greatcallathletics.com","https://www.sneakshero.com","https://www.footshop.hu"])add(origin+"/search?q="+q);
 }
 const shift=(attempt*5)%generic.length;
 for(const u of [...generic.slice(shift),...generic.slice(0,shift)])add(u);
 const unavailable=attempt%3!==0?unavailableHosts(previous):new Set<string>();
 const usable=out.filter(u=>!unavailable.has(new URL(u).hostname));
 // Blocked hosts are reconsidered every third attempt.
 const selected=usable.slice(0,6);
 return {term,urls:selected,skipped:out.filter(u=>!selected.includes(u)&&unavailable.has(new URL(u).hostname)).map(u=>new URL(u).hostname)};
}
// Discover public GET search forms. Never submit hidden fields or follow off-site form actions.
const formCache=new Map<string,{until:number,template:string}>();
async function searchForm(origin:string,term:string){
 const cached=formCache.get(origin);
 if(cached&&cached.until>Date.now())return cached.template.replace("LELTARQUERY",encodeURIComponent(term));
 const r=await get(origin+"/","page");
 if(!r?.bytes||!r.type.includes("html")||r.url.origin!==origin)return "";
 const $=cheerio.load(new TextDecoder().decode(r.bytes));
 let template="";
 $("form").each((_i,el)=>{
   const form=$(el);
   if(template||(form.attr("method")||"get").toLowerCase()!=="get")return;
   const field=form.find('input[type="search"],input[name="q"],input[name="search"],input[name="kereses"]').first();
   const key=field.attr("name")||"";
   const dest=allowed(form.attr("action")||"/","page",r.url.href);
   if(!dest||dest.origin!==origin||!/^[a-z0-9_-]{1,32}$/i.test(key)||!/^\/(?:[a-z]{2}\/)?(?:search|szukaj|haku|kereses|keres|suche|vyhledavani|s)?\/?$/i.test(dest.pathname))return;
   dest.search="";dest.searchParams.set(key,"LELTARQUERY");template=dest.href;
 });
 formCache.set(origin,{until:Date.now()+3600000,template});
 return template.replace("LELTARQUERY",encodeURIComponent(term));
}
async function searchPages(raw:string,id:string,links:string[],trace:string[],attempt=0,previous:string[]=[],barcode=""){
 const plan=searchPlans(barcode&&attempt%2===0?barcode:raw,links,attempt,previous);if(plan.skipped.length)trace.push("deferred unavailable sources: "+[...new Set(plan.skipped)].join(", "));trace.push("search strategy "+(attempt+1)+": "+plan.term.slice(0,100));
 const roots=article(raw)?["https://www.footshop.eu","https://www.sneakshero.com","https://www.bbbranded.com","https://greatcallathletics.com"]:footwear(raw)?["https://www.propom.hu","https://www.cerva.com"]:["https://hintaseuranta.fi","https://tagdip.pl","https://www.konyhagepmarkabolt.hu","https://haku.tuotetieto.fi"];
 const avoid=attempt%3?unavailableHosts(previous):new Set<string>();
 const extra=await Promise.all([0,1].map(n=>roots[(attempt+n)%roots.length]).filter(root=>!avoid.has(new URL(root).hostname)).map(root=>searchForm(root,barcode&&attempt%2===0?barcode:modelCode(raw)?.code||plan.term).catch(()=>"")));
 const categories:string[]=[];
 const code=modelCode(raw);
 if(code&&norm(code.brand)==="electrolux"&&/^(ew8\d|ep\d|pq\d|pd\d)/i.test(code.code)){
   categories.push("https://hintaseuranta.fi/valmistajat/electrolux","https://www.konyhagepmarkabolt.hu/vasarlas/electrolux/kiskeszulek/porszivok");
 }
 if(code&&norm(code.brand)==="electrolux"&&/^e\dt\d/i.test(code.code))categories.push("https://www.konyhagepmarkabolt.hu/vasarlas/electrolux/kisgepek/kenyerpiritok");
 if(code&&/^(bosch|siemens|samsung|philips|whirlpool|beko|aeg|xiaomi|sony|dyson|tefal|rowenta|hisense|lenovo|makita)$/i.test(code.brand))categories.push("https://hintaseuranta.fi/valmistajat/"+code.brand.toLowerCase());
 const urls=[...new Set([...categories,...extra.filter(Boolean),...plan.urls])].filter(x=>!avoid.has(new URL(x).hostname)).slice(0,6);
 trace.push("search hosts: "+urls.map(x=>new URL(x).hostname).join(", "));
 if(extra.some(Boolean))trace.push("catalog search: "+extra.filter(Boolean).map(u=>new URL(u).hostname).join(", "));
 const found=new Set<string>();const pages=await Promise.all(urls.map(async url=>({url,r:await get(url,"page",undefined,trace)})));
 for(const {url,r} of pages){if(!r?.bytes||!r.type.includes("html")){trace.push("search unavailable: "+new URL(url).hostname+(r?" HTTP "+r.status:""));continue;}
 const $=cheerio.load(new TextDecoder().decode(r.bytes));if(categories.includes(url))trace.push("category links: "+r.url.hostname+" "+$("a[href]").length);
 $("a[href]").each((_i,a)=>{const href=$(a).attr("href")||"",u=allowed(href,"page",r.url.href);if(!u||u.href===r.url.href)return;let slug="";try{slug=decodeURIComponent(u.pathname)}catch{return;}if(/(?:^|\/)(?:search|suche|kereses|categorysearch\.php)(?:\/|$)/i.test(slug))return;
 if((barcode&&matches(barcode,[slug,$(a).text()]))||productMatch(id,raw,[$(a).text(),$(a).attr("title"),$(a).find("img").attr("alt"),slug],[u.hostname.split(".").join(" ")]))found.add(u.href);});}
 trace.push("search product candidates: "+found.size);return [...found].slice(0,4);
}
// Free, bounded discovery in public product sitemaps of already approved sources.
async function sitemapSearch(raw:string,id:string,links:string[],trace:string[],attempt:number){
 const origins=[...new Set(links.map(x=>allowed(x,"page")?.origin).filter((x):x is string=>!!x))];
 if(!origins.length)return [];
 const offset=((article(raw)||/^bauknecht /i.test(raw)?attempt:Math.max(0,attempt-1))*2)%origins.length,selected=[...origins.slice(offset),...origins.slice(0,offset)].slice(0,2);
 const hits=new Set<string>();
 // Stream large sitemaps without constructing a DOM. Keep traversal bounded per run.
 const visited=new Set<string>();
 let remaining=24000000;
 const first=article(raw).split("-")[0]||footwear(raw)?.family||modelCode(raw)?.code.split(/[-/]/)[0]||"";
 const scan=async(url:string,depth:number,origin:string):Promise<void>=>{
   const u=allowed(url,"page");
   if(!u||depth>3||visited.has(u.href)||visited.size>=8||remaining<=0||u.origin!==origin)return;
   visited.add(u.href);
   if(!await permitted(u,"page")){trace.push("sitemap skipped: "+u.pathname);return;}
   const children:string[]=[];
   try{
     const res=await fetch(u,{redirect:"manual",signal:AbortSignal.timeout(8500),headers:{"User-Agent":bot,Accept:"application/xml,text/xml,text/plain"}});
     if(!res.ok||!res.body){trace.push("sitemap status: "+res.status+" "+u.hostname);await res.body?.cancel();return;}
     const reader=res.body.getReader(),decoder=new TextDecoder();
     let buf="",bytes=0,n=0,header=false;
     try{
       while(bytes<12000000&&remaining>0&&hits.size<3){
         const {value,done}=await reader.read();if(done)break;
         bytes+=value.length;remaining-=value.length;buf+=decoder.decode(value,{stream:true});
         if(!header){header=/<(?:\w+:)?(?:sitemapindex|urlset)\b/i.test(buf);if(!header){if(buf.length>8192){trace.push("sitemap type: "+res.headers.get("content-type")+" "+u.pathname);break;}continue;}}
         const re=/<loc\b[^>]*>([^<]{1,2500})<\/loc>/gi;
         let m,end=0;
         while((m=re.exec(buf))!==null){
           n++;end=re.lastIndex;
           const link=m[1].trim().replace(/&amp;/g,"&");
           const xml=/\.xml(?:\?|$)/i.test(link);
           if(!xml&&first&&!link.toLowerCase().includes(first.toLowerCase()))continue;
           const item=allowed(link,"page");if(!item||item.origin!==origin)continue;
           let slug="";try{slug=decodeURIComponent(item.pathname)}catch{continue;}
           if(xml){
             if(children.length<256&&!/blog|article|post|image|video|news|categor|collection/i.test(slug))children.push(item.href);
           }else if(productMatch(id,raw,[slug],[item.hostname.split(".").join(" ")]))hits.add(item.href);
         }
         buf=buf.slice(end).slice(-3000);
       }
     }finally{await reader.cancel().catch(()=>{});}
     trace.push("sitemap: "+u.hostname+" "+n+" links");
     const foundHere=()=>[...hits].some(link=>new URL(link).origin===origin);
     if(!foundHere()&&children.length){
       const priority=(x:string)=>article(raw)&&/products?-brand-nike/i.test(x)?5:/product/i.test(x)?3:/\/(?:int|hu)\//i.test(x)?2:1;
       children.sort((a,b)=>priority(b)-priority(a));
       const pages=children.filter(x=>/products?[_-]?\d*\.xml/i.test(x));
       const round=footwear(raw)?attempt:article(raw)?Math.floor(attempt/2):Math.max(0,attempt-1);
       const start=pages.length>2?(round*2)%pages.length:0;
       for(const child of [...children.slice(start),...children.slice(0,start)].slice(0,2)){
         if(foundHere()||remaining<=0)break;
         await scan(child,depth+1,origin);
       }
     }
   }catch{trace.push("sitemap unavailable: "+u.hostname);}
 };
 await Promise.all(selected.map(origin=>scan(origin+"/sitemap.xml",0,origin)));
 trace.push("public sitemap candidates: "+hits.size);return [...hits].slice(0,3);
}
// Optional operator-controlled SearXNG. No commercial search API key required.
function searchEndpoint(){try{const u=new URL(Deno.env.get("LELTAR25_SEARXNG_URL")||"");if(u.protocol!=="https:"||u.username||u.password||u.port||u.search||u.hash||!/(?:[a-z0-9-]+\.)+[a-z]{2,63}$/i.test(u.hostname))return null;u.pathname=u.pathname.replace(/\/+$/,"")+"/search";return u;}catch{return null;}}
function webCandidates(data:any,raw:string,id:string,trace:string[]){
 const found=new Set<string>(),unknown=new Set<string>();
 for(const hit of (Array.isArray(data?.results)?data.results:[]).slice(0,30)){
 if(typeof hit?.url!=="string")continue;
 let slug="";try{slug=decodeURIComponent(new URL(hit.url).pathname)}catch{continue;}
 if(!productMatch(id,raw,[hit.title,slug]))continue;
 const u=allowed(hit.url,"page");
 if(u){if(!/(?:^|\/)(?:search|suche|kereses|categorysearch\.php|collections)(?:\/|$)/i.test(u.pathname))found.add(u.href);}
 else{try{const host=new URL(hit.url).hostname;if(/^[a-z0-9.-]{1,253}$/i.test(host))unknown.add(host);}catch{}}
 }
 if(unknown.size)trace.push("web sources need review: "+[...unknown].slice(0,5).join(", "));
 return [...found].slice(0,4);
}
async function webSearch(raw:string,id:string,trace:string[]){
 const endpoint=searchEndpoint();if(!endpoint){trace.push("web search not configured: SearXNG");return [];}
 const found=new Set<string>();
 // Only product identity is sent, never stock counts, prices, account or customer data.
 for(const term of searchTerms(raw).slice(0,2)){
 try{const u=new URL(endpoint.href);u.searchParams.set("q",term.slice(0,200));u.searchParams.set("format","json");u.searchParams.set("language","hu-HU");u.searchParams.set("categories","general");
 const headers:Record<string,string>={Accept:"application/json","User-Agent":bot};const access=Deno.env.get("LELTAR25_SEARXNG_TOKEN");if(access)headers.Authorization="Bearer "+access;
 const res=await fetch(u,{headers,redirect:"error",signal:AbortSignal.timeout(7000)});
 if(!res.ok||!res.headers.get("content-type")?.includes("json")){trace.push("web search unavailable: HTTP "+res.status);await res.body?.cancel();break;}
 if(!res.body){trace.push("web search empty response");break;}
 const reader=res.body.getReader(),decoder=new TextDecoder();let size=0,body="";
 try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>1000000){await reader.cancel();throw Error("response too large");}body+=decoder.decode(value,{stream:true});}body+=decoder.decode();}finally{reader.releaseLock();}
 for(const url of webCandidates(JSON.parse(body),raw,id,trace))found.add(url);
 if(found.size>=3)break;
 }catch{trace.push("web search unavailable: request or response error");break;}
 }
 trace.push("web search candidates: "+found.size);return [...found].slice(0,4);
}
async function rpc(name:string,body:any){const r=await fetch(base+"/rest/v1/rpc/"+name,{method:"POST",headers:dbHeaders,body:JSON.stringify(body)});if(!r.ok)throw Error("RPC "+r.status);return r.json();}
async function rows(){const all:any[]=[];for(let offset=0;;offset+=500){const r=await fetch(base+"/rest/v1/leltar25_products?select=id,product,created_at,updated_at,archived&archived=eq.false&sheet_present=eq.true&order=id&limit=500&offset="+offset,{headers:dbHeaders});if(!r.ok)throw Error("Catalog "+r.status);const batch=await r.json();all.push(...batch);if(batch.length<500)return all;}}
function illustrative(p:any){return ["representative","generated"].includes(p.image_confidence);}
function learnedLinks(p:any,all:any[]){
 const own=identity(p),brand=wordsOf(own?.raw||"")[0],cat=String(p.cat||"").trim().toLowerCase();
 const ranked=new Map<string,{score:number,url:string}>();
 for(const row of all){const o=row.product,other=identity(o);
 if(!other||!o.image_url||!o.image_source||illustrative(o))continue;
 const u=allowed(o.image_source,"page");if(!u)continue;
 let slug="";try{slug=decodeURIComponent(u.pathname)}catch{continue;}
 // Legacy images can teach a source only if their product identifier also appears in the source URL.
 if(o.image_confidence!=="exact"&&!productMatch(other.id,other.raw,[slug],[u.hostname.split(".").join(" ")]))continue;
 const sameBrand=!!brand&&wordsOf(other.raw)[0]===brand,sameCat=!!cat&&String(o.cat||"").trim().toLowerCase()===cat;
 if(!sameBrand&&!sameCat)continue;
 const old=ranked.get(u.origin),score=(sameBrand?8:0)+(sameCat?3:0);
 ranked.set(u.origin,{score:(old?.score||0)+score,url:old?.url||u.href});
 }
 return [...ranked.values()].sort((a,b)=>b.score-a.score).slice(0,4).map(x=>x.url);
}
async function health(p:any){const u=allowed(p.image_url,"image");if(!u)return "unverified";try{if(!await permitted(u,"image"))return "unverified";const r=await request(u,"image",5000000);if(r?.status===404||r?.status===410)return "broken";if(!r?.bytes||!/^image\//i.test(r.type))return "unverified";const d=imageSize(r.bytes);return d.width&&d.height?"healthy":"unverified";}catch{return "unverified";}}
async function find(row:any,all:any[],skipReuse=false,trace:string[]=[],attempt=0,previous:string[]=[]){const p=row.product,id=identity(p);if(!id)return null;const vov=norm(id.raw);
 if(/^vovvgh/.test(vov)&&((vov.endsWith("glbk")&&wordsOf([p.title,p.model].join(" ")).some(t=>["feher","white"].includes(t)))||(vov.endsWith("glw")&&wordsOf([p.title,p.model].join(" ")).some(t=>["fekete","black"].includes(t))))){
   trace.push("Eltérő szín a típusszámban és a leírásban. Ellenőrizd a terméket.");return null;
 }
 const wanted=linkedEAN(p);
 const same=all.filter(x=>x.id!==row.id&&identity(x.product)?.id===id.id);
 // A previously verified GTIN can identify the same item despite different titles.
 if(wanted&&!skipReuse)for(const other of all){
   const o=other.product;
   if(other.id===row.id||o.image_confidence!=="exact"||ean13(o.image_ean)!==wanted||!ownPhoto(o.image_url))continue;
   const source=allowed(o.image_source,"page");if(!source)continue;
   const priorRaw=identity(o)?.raw||"";
   if(article(id.raw)&&article(priorRaw)!==article(id.raw))continue;
   const current=modelCode(id.raw),prior=modelCode(priorRaw);
   if(current&&prior&&(norm(current.code)!==norm(prior.code)||norm(current.brand)!==norm(prior.brand)))continue;
   const photo=await validImage(o.image_url,source.href);
   if(photo)return {image_url:photo.url,image_source:source.href,image_ean:wanted,image_confidence:"exact",image_method:"verified-ean",image_width:photo.width,image_height:photo.height,image_score:99};
 }
 if(!skipReuse)for(const other of same){const o=other.product;
 const required=linkedEAN(p);
 if(required&&required!==ean13(o.image_ean||o.ean||o.gtin13))continue;if(o.image_url&&o.image_source&&!["representative","generated"].includes(o.image_confidence)){const image=allowed(o.image_url,"image"),source=allowed(o.image_source,"page");if(image&&source){const exactLink=Array.isArray(p.links)&&p.links.includes(o.image_source);if(o.image_confidence!=="exact"&&!exactLink)continue;const verified=await validImage(image.href,source.href);if(verified)return {image_url:verified.url,image_source:source.href,image_confidence:"exact",image_method:"catalog-reuse",image_width:verified.width,image_height:verified.height,image_score:98};}}}
 const links=[...(Array.isArray(p.links)?p.links:[]),p.lookup_url,...same.flatMap(x=>Array.isArray(x.product.links)?x.product.links:[])].filter(x=>typeof x==="string");
 const blocked=attempt%3!==0?unavailableHosts(previous):new Set<string>();
 let manufacturerEAN="";
 const codeInfo=modelCode(id.raw);
 if(/^bauknecht\s/i.test(id.raw)&&!blocked.has("www.bauknecht.de")){
   const query=encodeURIComponent(id.raw.replace(/^bauknecht\s+/i,""));
   const r=await get("https://www.bauknecht.de/api/catalog_system/pub/products/search?ft="+query,"page",undefined,trace);
   if(r?.bytes&&r.type.includes("json"))try{
     const items=JSON.parse(new TextDecoder().decode(r.bytes));
     if(Array.isArray(items))for(const item of items.slice(0,20)){
       const u=allowed(item.link,"page"),name=String(item.productName||"");
       if(!u||u.hostname!=="www.bauknecht.de"||!standalone(name,id.raw)||!matches(norm(id.raw.replace(/^bauknecht\s+/i,"")),[u.pathname]))continue;
       if(!Array.isArray(item.items)||item.items.length!==1)continue;
       const variant=item.items[0],ean=ean13(variant.ean);
       if(!ean||linkedEAN(p)&&linkedEAN(p)!==ean)continue;
       links.push(u.href);
       manufacturerEAN=ean;
       trace.push("manufacturer match: "+name.slice(0,90)+" EAN "+ean);
       const rawImage=variant.images?.[0]?.imageUrl;
       if(typeof rawImage!=="string")continue;
       const source=photoCandidate(rawImage,u.href);
       if(!source||!/^bauknechtde\.vtex(?:img\.com\.br|assets\.com)$/.test(source.hostname)||!source.pathname.startsWith("/arquivos/ids/"))continue;
       const cdn=new URL(source.href);
       cdn.hostname="bauknechtde.vtexassets.com";
       const asset=cdn.pathname.match(/^\/arquivos\/ids\/(\d+)\//);
       if(!asset)continue;
       cdn.pathname="/arquivos/ids/"+asset[1]+"-800-auto";
       cdn.searchParams.set("width","800");cdn.searchParams.set("height","auto");cdn.searchParams.set("aspect","true");
       const photo=await validImage(cdn.href,u.href)||await validImage(source.href,u.href);
       if(photo)return {image_url:photo.url,image_source:u.href,image_confidence:"exact",image_method:"manufacturer-catalog",image_ean:ean,image_width:photo.width,image_height:photo.height,image_score:98};
     }
     trace.push("manufacturer catalog: "+links.length);
   }catch{}
 }
 if(codeInfo)trace.push("model code: "+codeInfo.brand+" "+codeInfo.code);
 const inferred:string[]=[];
 // Reuse a verified URL shape only for the same brand and model family.
 if(codeInfo)for(const other of all){
   const o=other.product;
   if(!o.image_source||!o.image_url||o.image_confidence!=="exact")continue;
   const prior=modelCode(identity(o)?.raw||"");
   if(!prior||norm(prior.brand)!==norm(codeInfo.brand)||norm(prior.code)===norm(codeInfo.code)||
      norm(prior.code).slice(0,3)!==norm(codeInfo.code).slice(0,3))continue;
   const u=allowed(o.image_source,"page");if(!u||u.search||prior.code.includes("/")||codeInfo.code.includes("/"))continue;
   const stem=u.pathname.replace(/\/$/,"");
   if(!stem.toLowerCase().endsWith("/"+prior.code.toLowerCase())&&!stem.toLowerCase().endsWith("-"+prior.code.toLowerCase()))continue;
   const suffix=stem.slice(-prior.code.length);
   u.pathname=stem.slice(0,-prior.code.length)+(suffix===suffix.toLowerCase()?codeInfo.code.toLowerCase():codeInfo.code)+(u.pathname.endsWith("/")?"/":"");
   if(!inferred.includes(u.href))inferred.push(u.href);
   if(inferred.length===2)break;
 }
 if(inferred.length)trace.push("related model paths: "+inferred.length);
 const verifiedSources:Record<string,string[]>={
   electroluxew82u2db:["https://tagdip.pl/p/127511/odkurzacz-pionowy-electrolux-aqua-800-ew82u2db","https://haku.tuotetieto.fi/1809327","https://hintaseuranta.fi/imurit/electrolux-800-sarja-3-in-1-wet-dry-ew82u2db-varsi-imuri/14878287"]
 };
 const modelKey=codeInfo?norm(codeInfo.brand+codeInfo.code):"";
 const vendors:Record<string,string[]>={
   bauknecht:["https://www.bauknecht.de","https://www.moebelplus.de"],
   cerva:["https://www.cerva.com","https://www.propom.hu"],
   vov:["https://vovelectro.sk"],
   electrolux:["https://www.konyhagepmarkabolt.hu","https://hintaseuranta.fi"],
   runstar:["https://www.runstar.com"],
   bosch:["https://www.bosch-home.com"],
   siemens:["https://www.siemens-home.bsh-group.com"]
 };
 const vendorRoots=article(id.raw)?["https://sportshowroom.hu","https://www.sneakshero.com","https://www.bbbranded.com","https://www.footshop.hu"]:vendors[wordsOf(id.raw)[0]]||[];
 const automatic=[...(all.length?verifiedSources[modelKey]||[]:[]),...manufacturerPages(id.raw),...inferred,...slugPages(id.raw)].filter(u=>!blocked.has(new URL(u).hostname));
 const direct=[...new Set([...links,...automatic])].filter(x=>{const u=allowed(x,"page");return u&&!blocked.has(u.hostname)}).slice(0,6);
 if(ean13(id.raw))trace.push("EAN: "+id.raw);
 const directHits=await Promise.all(direct.map(u=>fromPage(u,id.id,trace,id.raw)));
 const barcodes=[...new Set(trace.filter(t=>t.startsWith("matched EAN: ")).map(t=>ean13(t.slice(13))).filter(Boolean))];
 const expected=linkedEAN(p)||manufacturerEAN;
 if(barcodes.length>1&&!expected){trace.push("conflicting EANs: manual review");return null;}
 if(expected&&barcodes.length&&!barcodes.includes(expected)){trace.push("EAN mismatch: manual review");return null;}
 const exact=directHits.filter(h=>!expected||!h||h.image_ean===expected);
 const bestExact=exact.filter(x=>x!==null).sort((a,b)=>Number(b?.image_score||0)-Number(a?.image_score||0)||Math.min(1600,Math.min(b!.image_width,b!.image_height))-Math.min(1600,Math.min(a!.image_width,a!.image_height)))[0];if(bestExact)return bestExact;
 const learned=learnedLinks(p,all);if(learned.length)trace.push("learned sources: "+learned.length);
 const discovered=expected||barcodes[0]||"";
 const alternatives=(await searchPages(id.raw,id.id,[...links,...learned],trace,attempt,previous,discovered)).filter(u=>!direct.includes(u));
 const accept=(h:any)=>!h||(!discovered||h.image_ean===discovered);
 const hits=(await Promise.all(alternatives.slice(0,3).map(u=>fromPage(u,id.id,trace,id.raw)))).filter(accept);
 const usable=hits.filter(x=>x!==null);if(usable.length>1)trace.push("independently matched pages: "+usable.length);
 if(usable.length)return usable.sort((a,b)=>Number(b?.image_score||0)-Number(a?.image_score||0)||Math.min(1600,Math.min(b!.image_width,b!.image_height))-Math.min(1600,Math.min(a!.image_width,a!.image_height)))[0];
 if(attempt>0||footwear(id.raw)||article(id.raw)||/^bauknecht /i.test(id.raw)){
 const sitemapUrls=(await sitemapSearch(id.raw,id.id,[...vendorRoots,...learned,...links,...manufacturerPages(id.raw)].filter(link=>{const u=allowed(link,"page");return u&&!blocked.has(u.hostname)}),trace,attempt)).filter(u=>!direct.includes(u)&&!alternatives.includes(u));
 const matches=await Promise.all(sitemapUrls.map(u=>fromPage(u,id.id,trace,id.raw)));
 const best=matches.filter(accept).filter(x=>x!==null).sort((a,b)=>Number(b?.image_score||0)-Number(a?.image_score||0))[0];
 if(best)return {...best,image_method:"sitemap-search"};
 }
 const webUrls=(await webSearch(id.raw,id.id,trace)).filter(u=>!direct.includes(u)&&!alternatives.includes(u));
 const webHits=await Promise.all(webUrls.slice(0,3).map(u=>fromPage(u,id.id,trace,id.raw)));
 const best=webHits.filter(accept).filter(x=>x!==null).sort((a,b)=>Number(b?.image_score||0)-Number(a?.image_score||0))[0];
 return best?{...best,image_method:"web-search"}:null;
}
// Store verified product photos in the existing public inventory photo bucket.
async function mirrorPhoto(raw:string,source:string){
 if(ownPhoto(raw))return null;
 const u=photoCandidate(raw,source);if(!u)return null;
 const r=await get(u.href,"image");if(!r?.bytes)return null;
 const mime=r.type.split(";")[0].trim().toLowerCase(),extensions:Record<string,string>={"image/jpeg":"jpg","image/png":"png","image/webp":"webp"};
 const ext=extensions[mime];if(!ext)return null;
 let d;try{d=imageSize(r.bytes)}catch{return null;}
 const w=d.width||0,h=d.height||0;if(w<250||h<250||Math.max(w,h)/Math.min(w,h)>3.5)return null;
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",r.bytes)),v=>v.toString(16).padStart(2,"0")).join("");
 const path="smart-engine/"+hash+"."+ext;
 const put=await fetch(base+"/storage/v1/object/leltar25-photos/"+path,{method:"POST",headers:{...dbHeaders,"Content-Type":mime,"x-upsert":"true","Cache-Control":"max-age=31536000"},body:r.bytes});
 if(!put.ok){await put.body?.cancel();return null;}await put.body?.cancel();
 return {image_url:base+"/storage/v1/object/public/leltar25-photos/"+path,image_original_url:r.url.href,image_width:w,image_height:h};
}
async function save(row:any,result:any){const q=new URLSearchParams({id:"eq."+row.id,archived:"eq.false",sheet_present:"eq.true",updated_at:"eq."+row.updated_at});if(row.product.image_url)q.set("product->>image_url","eq."+row.product.image_url);else q.set("or","(product->>image_url.is.null,product->>image_url.eq.)");
 const r=await fetch(base+"/rest/v1/leltar25_products?"+q,{method:"PATCH",headers:{...dbHeaders,Prefer:"return=representation"},body:JSON.stringify({product:{...row.product,...result},updated_at:new Date().toISOString()})});if(!r.ok)throw Error("Save "+r.status);return (await r.json()).length===1;}
async function fingerprint(p:any){const input=JSON.stringify([p.title||"",p.model||"",p.cat||"",p.links||[],p.lookup_url||"",...(p.ean||p.gtin13||p.barcode?[p.ean||p.gtin13||p.barcode]:[]),p.image_url||"",p.image_confidence||""]);const hash=new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(input)));return Array.from(hash,x=>x.toString(16).padStart(2,"0")).join("");}
async function attempts(){const out:any[]=[];for(let offset=0;;offset+=500){const r=await fetch(base+"/rest/v1/leltar25_image_attempts?select=product_id,fingerprint,attempts,last_attempt,next_attempt,status,trace&order=product_id&limit=500&offset="+offset,{headers:dbHeaders});if(!r.ok)throw Error("Retry queue "+r.status);const batch=await r.json();out.push(...batch);if(batch.length<500)return new Map(out.map(a=>[a.product_id,a]));}}
async function record(id:string,fp:string,count:number,status:string,trace:string[],mode="health"){const hours=status==="not_found"?(mode==="missing"?(count<=5?1/60:Math.min(168,Math.pow(2,Math.min(count-6,10))*5/60)):Math.min(168,Math.pow(2,Math.min(count-1,8)))):status==="error"?(mode==="missing"&&count<=5?1/60:1):(status==="healthy"||status==="saved")?168:status==="unverified"?72:status==="broken"?24:0;const now=new Date();const r=await fetch(base+"/rest/v1/leltar25_image_attempts?on_conflict=product_id",{method:"POST",headers:{...dbHeaders,Prefer:"resolution=merge-duplicates,return=minimal"},body:JSON.stringify({product_id:id,fingerprint:fp,attempts:count,last_attempt:now.toISOString(),next_attempt:new Date(hours===1/60?Math.floor(now.getTime()/60000)*60000+60000:now.getTime()+hours*3600000).toISOString(),status,trace:trace.slice(-48)})});if(!r.ok)throw Error("Retry record "+r.status);}
Deno.serve(async req=>{if(req.method!=="POST")return new Response("Method not allowed",{status:405});const token=req.headers.get("x-leltar25-cron")||"";if(token.length!==64)return new Response("Forbidden",{status:403});try{if(await rpc("leltar25_check_import_token",{p_token:token})!==true)return new Response("Forbidden",{status:403});
 const body=await req.json().catch(()=>({})),all=await rows();const dry=body.dry_run===true;
 // Authenticated repair of this one already matched legacy inventory photo; no arbitrary URL fetching.
 if(body.repair_dbif93===true&&!dry){
 const row=all.find(x=>x.id==="66405c37-32f6-4469-95a7-327094a18487");
 if(!row||identity(row.product)?.id!=="bauknechtdbif93lbx")return Response.json({status:"target_missing_or_changed"});
 const p=row.product;if(String(p.image_url||"").startsWith(base+"/storage/v1/object/public/leltar25-photos/"))return Response.json({status:"already_local",image:p.image_url});
 const choices=[{url:p.image_url,source:p.image_source},{url:"https://bauknechtde.vtexassets.com/arquivos/ids/166950-800-auto?v=638983617698670000&width=800&height=auto&aspect=true",source:"https://www.bauknecht.de/bauknecht-insel-dunstabzugshaube-dbif-93-lb-x-859991557330/p"}];
 for(const c of choices){if(typeof c.url!=="string"||typeof c.source!=="string")continue;
 try{const local=await mirrorPhoto(c.url,c.source);if(!local)continue;const saved=await save(row,{...local,image_source:c.source,image_method:"local-photo-repair"});return Response.json({status:saved?"saved":"changed",image:local.image_url,width:local.image_width,height:local.image_height});}catch{}}
 return Response.json({status:"image_unavailable"});
 }
 const missing=all.filter(x=>!String(x.product.image_url||"").trim()&&identity(x.product));
 const upgrades=all.filter(x=>illustrative(x.product)&&identity(x.product));
 const checks=all.filter(x=>x.product.image_url&&!illustrative(x.product)&&allowed(x.product.image_url,"image"));const target=dry&&typeof body.test_id==="string"?all.find(x=>x.id===body.test_id):null;
 if(dry&&!target)return Response.json({status:"no_test_target",missing:missing.length});
 if(dry&&body.plan_test===true&&target){const id=identity(target.product),learned=learnedLinks(target.product,all);return Response.json({status:"ok",learned_sources:learned,plans:id?[0,1,2].map(n=>searchPlans(id.raw,learned,n,Array.isArray(body.previous_trace)?body.previous_trace.filter((x:any)=>typeof x==="string").slice(0,48):[])):[]});}
 if(dry&&body.web_search_test===true&&target){const id=identity(target.product),trace:string[]=[];const urls=id?await webSearch(id.raw,id.id,trace):[];return Response.json({status:"ok",web_search_configured:!!searchEndpoint(),candidates:urls,trace});}
 const queue=await attempts();const candidates=await Promise.all([...missing,...upgrades.filter(x=>x.product.image_url),...checks].map(async row=>{const fp=await fingerprint(row.product),old=queue.get(row.id),same=old?.fingerprint===fp;const mode=!row.product.image_url?"missing":illustrative(row.product)?"upgrade":"health";return {row,fp,mode,count:same?old.attempts:0,due:same?Date.parse(old.next_attempt):0,previous:same?old.status:"",previousTrace:same&&Array.isArray(old.trace)?old.trace:[]};}));
 const priority={missing:0,upgrade:1,health:2};const ready=candidates.filter(x=>x.due<=Date.now()).sort((a,b)=>priority[a.mode as keyof typeof priority]-priority[b.mode as keyof typeof priority]||Number(a.count>0)-Number(b.count>0)||a.due-b.due||(a.mode==="missing"?Date.parse(b.row.created_at||"")-Date.parse(a.row.created_at||""):0)||a.count-b.count||a.row.id.localeCompare(b.row.id));
 const selected=target?[{row:target,fp:await fingerprint(target.product),count:0,previous:"",previousTrace:[],mode:body.health===true?"health":illustrative(target.product)?"upgrade":"missing"}]:ready.slice(0,1);
 const results=[];for(const item of selected){const {row,fp,count,mode,previous,previousTrace}=item;const trace:string[]=[];try{
 let result:any=null,status="not_found",n=count+1;
 if(mode==="health"){status=await health(row.product);trace.push("health: "+status);n=status==="broken"?(previous==="broken"?count+1:1):0;
 if(status==="broken"&&previous==="broken"&&count>=1&&identity(row.product)){result=await find(row,all,true,trace);if(result?.image_url===row.product.image_url||Number(result?.image_score||0)<98)result=null;}}
 else {
 const blind=dry&&body.catalog_only===true;
 const queryRow=blind?{id:row.id,product:{title:row.product.title,model:row.product.model}}:row;
 result=await find(queryRow,blind?[]:all,blind||mode==="upgrade"||(dry&&body.skip_reuse===true),trace,dry?Math.min(5,Math.max(0,Number(body.test_attempt)||0)):count,previousTrace);if(mode==="upgrade"&&Number(result?.image_score||0)<98){trace.push("replacement below strict threshold");result=null;}}
 if(result&&!dry&&!ownPhoto(result.image_url)){try{const local=await mirrorPhoto(result.image_url,result.image_source);if(local){result={...result,...local};trace.push("photo stored in own bucket");}else trace.push("local storage unavailable; keeping verified source");}catch{trace.push("local storage unavailable; keeping verified source");}}
 const saved=!!result&&!dry&&await save(row,result);if(result)status=dry?"found":saved?"saved":"changed";
 if(!dry)await record(row.id,saved?await fingerprint({...row.product,...result}):fp,n,status,trace,mode);
 results.push({id:row.id,mode,status,found:!!result,saved,...(dry?{trace,method:result?.image_method,...(result?{image:result.image_url,source:result.image_source,width:result.image_width,height:result.image_height,score:result.image_score}:{})}:{})});
 }catch(e){if(!dry)await record(row.id,fp,count+1,"error",[...trace,String(e).slice(0,100)],mode);results.push({id:row.id,found:false,saved:false,error:String(e).slice(0,100)});}}
 return Response.json({status:"ok",dry_run:dry,missing:missing.length,upgrades:upgrades.length,health_checks:checks.length,due:ready.length,results});}catch(e){console.error("Smart Image Engine:",String(e).slice(0,180));return Response.json({status:"failure"},{status:500});}});
