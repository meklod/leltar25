// Leltar Smart Image Engine. No external API or AI key.
// Only supported public product sites and verified image hosts are contacted.
import * as cheerio from "npm:cheerio@1.0.0";
import robotsParser from "npm:robots-parser@3.0.1";
import {imageSize} from "npm:image-size@2.0.2";
const base=Deno.env.get("SUPABASE_URL")!,key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const dbHeaders={apikey:key,Authorization:"Bearer "+key,"Content-Type":"application/json"};
const bot="Leltar25ImageBot";
const pageDomains="11teamsports.hu allegro.hu arukereso.hu vevor.com grx.hu hldirect.co interlook.eu joom.com kaldiker.hu mawaa.de mirevaldo.com ortorex.hu berlingerhaus.com skstore.eu sportano.hu thesolesupplier.co.uk top4running.hu top4sport.hu vivax.com vivosun.com vovtrade.com warsawsneakerstore.com alarmkucko.hu alza.hu amazon.co.uk amazon.com amazon.com.be amazon.de amazon.ie amazon.it amazon.sg bauknecht.de bauknecht.ch beko.com conrad.hu deschouwwitgoed.nl desertcart.hu emag.hu euronics.de exclusivepen.eu footshop.hu fruugo.hu hevesimuszaki.hu maxx-world.de mediamarkt.at mediamarkt.de mediamarkt.hu medimax.de nextdirect.com otto.de profiprotekt.hu se.com sportinn.com.tr thestreets.hu vinted.hu xupe.hu moebelplus.de bosch-home.com siemens-home.bsh-group.com geizhals.de nike.com adidas.com".split(" ");
const imageHosts="48y9ftle.cdn.imgeng.in asset.conrad.com assets.mmsrg.com atmultibrand.vtexassets.com bakistore.hu bancros-products-images.s3.eu-north-1.amazonaws.com bauknechtde.vtexassets.com bucket-berlinger.appforge.hu cdn.electronicpartner.io cdn.expert.de cdn.shopify.com cdn.sneakshero.com cdn.xupe.hu digitalassets-cdn.thron.com download.se.com files.refurbed.com grailify.com greatcallathletics.com gzhls.at image.goat.com image.next.vivosun.com imagedelivery.net images2.wagcdn.com img.moebelplus.de karnam.store kobra.odkarla.cz m.media-amazon.com media.s-bol.com media3.bsh-group.com protekt.cdn.shoprenter.hu res.cloudinary.com samus.ro sonoff.tech static.ftshp.digital static.nike.com static.shiekh.com statics.whentocop.fr web-res.midea.com www.alarmkucko.hu www.bbbranded.com www.buzzsneakers.hu www.bzronline.com www.eurotech.ee www.executivepensdirect.com www.jdsports.hu www.nike.qa www.parrotuncle.co.uk www.shoppingfever.de www.snipesusa.com www.sportvision.bg www.usatobusiness.it i.otto.de images.otto.de img.alza.cz img.alza.hu".split(" ");
function allowed(raw:string,kind:"page"|"image",relative?:string):URL|null{
 try{const u=new URL(raw,relative);if(u.protocol!=="https:"||u.port||u.username||u.password||u.href.length>2500)return null;
 const h=u.hostname.toLowerCase(),page=pageDomains.some(d=>h===d||h==="www."+d||(["arukereso.hu","vevor.com","berlingerhaus.com"].includes(d)&&h.endsWith("."+d)));
 if(!page&&!(kind==="image"&&imageHosts.includes(h)))return null;u.hash="";return u;}catch{return null;}
}
async function request(u:URL,kind:"page"|"image",limit:number,robots=false){
 let current=u;
 for(let i=0;i<4;i++){const r=await fetch(current,{redirect:"manual",signal:AbortSignal.timeout(6000),headers:{"User-Agent":bot,Accept:kind==="image"?"image/jpeg,image/png,image/webp,image/gif":"text/html,text/plain,application/xhtml+xml"}});
 if(r.status>=300&&r.status<400){const next=allowed(r.headers.get("location")||"",kind,current.href);await r.body?.cancel();if(!next||(!robots&&!(await permitted(next,kind))))return null;current=next;continue;}
 if(!r.ok||!r.body||Number(r.headers.get("content-length")||0)>limit){await r.body?.cancel();return {status:r.status,url:current,bytes:null,type:""};}
 const reader=r.body.getReader(),parts:Uint8Array[]=[];let size=0;
 try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>limit){await reader.cancel();return null;}parts.push(value);}}finally{reader.releaseLock();}
 const bytes=new Uint8Array(size);let offset=0;for(const p of parts){bytes.set(p,offset);offset+=p.length;}
 return {status:r.status,url:current,bytes,type:r.headers.get("content-type")||""};
 }return null;
}
const robotCache=new Map<string,Promise<any>>();
async function permitted(u:URL,kind:"page"|"image"){
 if(!robotCache.has(u.origin)){robotCache.set(u.origin,(async()=>{try{const url=new URL("/robots.txt",u.origin);const r=await request(url,kind,256000,true);if(r?.status===404||r?.status===410)return true;if(!r?.bytes)return false;return robotsParser(url.href,new TextDecoder().decode(r.bytes));}catch{return false;}})());}
 const rule=await robotCache.get(u.origin);return rule===true||(rule!==false&&rule.isAllowed(u.href,bot)!==false);
}
async function get(raw:string,kind:"page"|"image",relative?:string){
 try{const u=allowed(raw,kind,relative);if(!u||!await permitted(u,kind))return null;return await request(u,kind,kind==="page"?2000000:5000000);}catch{return null;}
}
const norm=(s:unknown)=>String(s??"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().replace(/[^a-z0-9]/g,"");
function identity(p:any){
 const title=String(p.title||"").trim(), model=String(p.model||"").split(",")[0].trim();
 // A shoe article number is more discriminating than a product-family name.
 const sku=/^[A-Z0-9]{3,12}[-/ ][A-Z0-9]{2,6}$/i.test(title)&&/\d/.test(title)&&/[a-z]/i.test(title);
 const raw=sku?title:model||title;
 const id=norm(raw);
 return id.length>=5&&/\d/.test(id)?{raw,id}:null;
}
function matches(id:string,values:unknown[]){return values.some(v=>{const words=String(v??"").normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase().match(/[a-z0-9]+/g)||[];for(let i=0;i<words.length;i++){let joined="";for(let j=i;j<words.length&&joined.length<id.length;j++){joined+=words[j];if(joined===id)return true;}}return false;});}
function productMatch(id:string,raw:string,values:unknown[],brandFields:unknown[]=[]){
 if(matches(id,values))return true;
 const words=raw.trim().split(/\s+/),brand=words.shift()||"",code=norm(words.join(" "));
 // Split brand and full model only if the latter is a distinctive identifier.
 return /^[a-z][a-z0-9-]{2,}$/i.test(brand)&&code.length>=5&&/\d/.test(code)&&/[a-z]/i.test(code)&&matches(code,values)&&matches(norm(brand),[...values,...brandFields]);
}
function images(v:any):string[]{if(typeof v==="string")return [v];if(Array.isArray(v))return v.flatMap(images);if(v&&typeof v==="object")return images(v.contentUrl||v.url||v["@id"]);return [];}
function products(v:any,depth=0):any[]{if(!v||typeof v!=="object"||depth>12)return [];if(Array.isArray(v))return v.flatMap(x=>products(x,depth+1));const t=Array.isArray(v["@type"])?v["@type"]:[v["@type"]];const own=t.some((x:any)=>String(x).split("/").pop()==="Product")?[v]:[];return own.concat(products(v["@graph"],depth+1),products(v.mainEntity,depth+1));}
async function validImage(raw:string,relative:string){const r=await get(raw,"image",relative);if(!r?.bytes||!/^image\/(jpeg|png|webp|gif|avif)\b/i.test(r.type))return null;try{const d=imageSize(r.bytes);if((d.width||0)<250||(d.height||0)<250||Math.max(d.width,d.height)/Math.min(d.width,d.height)>4)return null;return r.url.href;}catch{return null;}}
async function fromPage(url:string,id:string,trace:string[]=[],raw=""){const r=await get(url,"page");if(!r?.bytes||!r.type.includes("html")){trace.push("page unavailable: "+(allowed(url,"page")?.hostname||"unsupported")+(r?" HTTP "+r.status:""));return null;}const $=cheerio.load(new TextDecoder().decode(r.bytes));
 const candidates:string[]=[];
 $("script[type='application/ld+json']").each((_i,el)=>{try{for(const p of products(JSON.parse($(el).text()))){if(productMatch(id,raw,[p.name,p.mpn,p.sku,p.model,p.productID,String(p.brand?.name||p.brand||'')+' '+String(p.name||'')],[p.brand?.name||p.brand,p.manufacturer?.name]))candidates.push(...images(p.image));}}catch{}});
 const title=$("meta[property='og:title']").attr("content")||$("title").text();
 const heading=$("h1").first().text(),ogType=$("meta[property='og:type']").attr("content")||"";
 const canonical=$("link[rel='canonical']").attr("href")||r.url.href;
 let slug="";try{slug=decodeURIComponent(new URL(canonical,r.url.href).pathname)}catch{}
 const hasProduct=$("[itemtype*='schema.org/Product']").length>0||ogType.toLowerCase().includes("product")||$("meta[property='product:price:amount']").length>0;
 // Never accept a generic search-results page or a category banner.
 const brandFields=[$("meta[property='og:site_name']").attr("content"),$("meta[property='product:brand']").attr("content"),$("[itemprop='brand']").first().text(),r.url.hostname.split(".").join(" ")];
 const primaryMatch=productMatch(id,raw,[title,heading],brandFields);
 const pagePath=new URL(r.url.href).pathname.toLowerCase();
 const listing=/(?:^|\/)(?:search|suche|kereses|categorysearch\.php|collections)(?:\/|$)/.test(pagePath);

 if(primaryMatch&&!listing&&(hasProduct||heading.trim())){
   for(const selector of ["meta[property='og:image:secure_url']","meta[property='og:image']","meta[name='twitter:image']","link[rel='image_src']"]){const v=$(selector).attr("content")||$(selector).attr("href");if(v)candidates.push(v);}
   $("[itemprop='image'],img[data-main-image],img#landingImage,img#main-image").each((_i,el)=>{const a=$(el);const v=a.attr("content")||a.attr("data-src")||a.attr("src");if(v)candidates.push(v);});
 }
 // A gallery image bearing the exact model identifier is independently useful.
 if(primaryMatch&&!listing)$("img").each((_i,el)=>{const a=$(el);const v=a.attr("data-src")||a.attr("src");if(v&&matches(id,[a.attr("alt"),v]))candidates.push(v);});
 trace.push("page "+r.url.hostname+": "+candidates.length+" image candidates");
 for(const v of [...new Set(candidates)].slice(0,5)){const image=await validImage(v,r.url.href);if(image)return {image_url:image,image_source:r.url.href,image_confidence:"exact",image_method:"smart-engine"};}
 return null;
}
function searches(raw:string){const q=encodeURIComponent(raw);return ["https://www.arukereso.hu/CategorySearch.php?st="+q,"https://www.alza.hu/search.htm?exps="+q,"https://www.otto.de/suche/"+q+"/"];}
async function searchPages(raw:string,id:string){const found=new Set<string>();for(const url of searches(raw)){const r=await get(url,"page");if(!r?.bytes||!r.type.includes("html"))continue;const $=cheerio.load(new TextDecoder().decode(r.bytes));$("a[href]").each((_i,a)=>{const href=$(a).attr("href")||"",u=allowed(href,"page",r.url.href);if(u&&u.href!==r.url.href&&matches(id,[$(a).text(),decodeURIComponent(u.pathname)]))found.add(u.href);});if(found.size>=3)break;}return [...found].slice(0,3);}
async function rpc(name:string,body:any){const r=await fetch(base+"/rest/v1/rpc/"+name,{method:"POST",headers:dbHeaders,body:JSON.stringify(body)});if(!r.ok)throw Error("RPC "+r.status);return r.json();}
async function rows(){const r=await fetch(base+"/rest/v1/leltar25_products?select=id,product,updated_at,archived&archived=eq.false&order=id&limit=1000",{headers:dbHeaders});if(!r.ok)throw Error("Catalog "+r.status);return await r.json() as any[];}
async function find(row:any,all:any[],skipReuse=false,trace:string[]=[]){const p=row.product,id=identity(p);if(!id)return null;const same=all.filter(x=>x.id!==row.id&&identity(x.product)?.id===id.id);
 if(!skipReuse)for(const other of same){const o=other.product;if(o.image_url&&o.image_source&&!["representative","generated"].includes(o.image_confidence)){const image=allowed(o.image_url,"image"),source=allowed(o.image_source,"page");if(image&&source){return {image_url:image.href,image_source:source.href,image_confidence:o.image_confidence||"exact",image_method:"catalog-reuse"};}}}
 const links=[...(Array.isArray(p.links)?p.links:[]),p.lookup_url,...same.flatMap(x=>Array.isArray(x.product.links)?x.product.links:[])].filter(x=>typeof x==="string");
 for(const u of [...new Set(links)].slice(0,3)){const result=await fromPage(u,id.id,trace,id.raw);if(result)return result;}
 for(const u of await searchPages(id.raw,id.id)){const result=await fromPage(u,id.id,trace,id.raw);if(result)return result;}return null;
}
async function save(row:any,result:any){const q=new URLSearchParams({id:"eq."+row.id,archived:"eq.false",updated_at:"eq."+row.updated_at,or:"(product->>image_url.is.null,product->>image_url.eq.)"});
 const r=await fetch(base+"/rest/v1/leltar25_products?"+q,{method:"PATCH",headers:{...dbHeaders,Prefer:"return=representation"},body:JSON.stringify({product:{...row.product,...result},updated_at:new Date().toISOString()})});if(!r.ok)throw Error("Save "+r.status);return (await r.json()).length===1;}
Deno.serve(async req=>{if(req.method!=="POST")return new Response("Method not allowed",{status:405});const token=req.headers.get("x-leltar25-cron")||"";if(token.length!==64)return new Response("Forbidden",{status:403});try{if(await rpc("leltar25_check_import_token",{p_token:token})!==true)return new Response("Forbidden",{status:403});
 const body=await req.json().catch(()=>({})),all=await rows();const dry=body.dry_run===true;
 const missing=all.filter(x=>!String(x.product.image_url||"").trim()&&identity(x.product));const target=dry&&typeof body.test_id==="string"?all.find(x=>x.id===body.test_id):null;
 if(dry&&!target)return Response.json({status:"no_test_target",missing:missing.length});
 const selected=target?[target]:missing.length?[missing[Math.floor(Date.now()/600000)%missing.length]]:[];
 const results=[];for(const row of selected){const trace:string[]=[];const result=await find(row,all,dry&&body.skip_reuse===true,trace);const saved=!!result&&!dry&&await save(row,result);results.push({id:row.id,found:!!result,saved,...(dry?{trace,method:result?.image_method,...(result?{image:result.image_url,source:result.image_source}:{})}:{})});}
 return Response.json({status:"ok",dry_run:dry,missing:missing.length,results});}catch(e){console.error("Smart Image Engine:",String(e).slice(0,180));return Response.json({status:"failure"},{status:500});}});
