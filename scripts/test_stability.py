"""Regression checks with generated XLSX and mocked search calls; no production writes."""
import datetime as dt
import io
import os
import unittest
from unittest.mock import patch
from openpyxl import Workbook
import sync_inventory as inv
import shoe_lookup as shoes
import image_lookup as images
import product_lookup as products

NOW=dt.datetime(2026,12,10,18,tzinfo=dt.timezone.utc)
def tech(row=4,title="MOSÓGÉP",model="TEST",price="20 000 Ft",gar="",new=False,**kw):
    return {"row":row,"title":title,"model":model,"price":price,"cat":"Mosógépek","gar":gar,"qty":"","links":[],"new":new,**kw}
def shoe(row=1,sku="DD1391-100",model="",**kw):
    return {"row":row,"title":sku,"model":model,"price":"","cat":"Cipők","sizes":"42","links":[],"new":False,**kw}
def workbook(tech_rows=(),shoe_rows=(),valid=True,missing_sheet=False):
    w=Workbook();t=w.active;t.title="Műszaki cikk"
    t["B3"]="LEÍRÁS";t["D3"]="ÁR" if valid else "wrong"
    for r in tech_rows:t.append(r)
    if not missing_sheet:
        s=w.create_sheet("CIPŐ")
        for r in shoe_rows:s.append(r)
    b=io.BytesIO();w.save(b);return b.getvalue()

class ImportTests(unittest.TestCase):
    def test_import_columns(self):
        rows,n,s=inv.parse_workbook(workbook([["TV","TEST","12HÓ",50000,2]],[["DD1391-100","42, 43",20000]]),[])
        self.assertEqual((n,s),(1,1))
        self.assertEqual((rows[0]["price"],rows[0]["gar"],rows[0]["qty"]),("50 000 Ft","12HÓ","2"))
        self.assertEqual((rows[1]["title"],rows[1]["sizes"],rows[1]["price"]),("DD1391-100","42, 43","20 000 Ft"))
    def test_missing_model(self):
        rows,n,s=inv.parse_workbook(workbook([["TV",None,None,10000]]),[])
        self.assertEqual((n,s,rows[0]["model"]),(1,0,""))
    def test_header_guard(self):
        with self.assertRaises(ValueError):inv.parse_workbook(workbook(valid=False),[])
    def test_missing_sheet_guard(self):
        with self.assertRaises(ValueError):inv.parse_workbook(workbook(missing_sheet=True),[])
    def test_invalid_export(self):
        with self.assertRaises(Exception):inv.parse_workbook(b"HTML error",[])
    def test_bad_sku_ignored(self):
        rows,n,s=inv.parse_workbook(workbook([], [["CIKKSZÁM","Méret","Ár"],["garbage"],["DD1391-100","42",20000]]),[])
        self.assertEqual((n,s),(0,1))
    def test_known_shoe_name(self):
        rows,_,_=inv.parse_workbook(workbook([], [["dd1391100","42",20000]]),[shoe(model="Nike Dunk Low")])
        self.assertEqual(rows[0]["model"],"Nike Dunk Low")
    def test_known_category(self):
        rows,_,_=inv.parse_workbook(workbook([["mosógép","different",None,20]]),[tech()])
        self.assertEqual(rows[0]["cat"],"Mosógépek")
    def test_safe_links(self):
        self.assertIsNone(inv.safe_link("javascript:alert(1)"))
        self.assertIsNone(inv.safe_link("https://user:pass@example.org/"))
        self.assertIsNone(inv.safe_link("https://example.org/a b"))
        self.assertIsNone(inv.safe_link("https://example.org:bad/a"))
        self.assertEqual(inv.safe_link("https://example.org/p?utm_source=x&size=42"),"https://example.org/p?size=42")
    def test_price(self):
        self.assertEqual(inv.price(20000),"20 000 Ft")
        self.assertEqual(inv.price("  30 000  "),"30 000 Ft")
        self.assertEqual(inv.price(None),"")
    def test_no_large_deletion_extra_fetch(self):
        p=[tech()]
        f=unittest.mock.Mock(return_value=workbook([["MOSÓGÉP","TEST"]]))
        inv.confirmed_import(p,p,f)
        self.assertEqual(f.call_count,1)
    def test_large_delete_confirmed(self):
        p=[tech(i) for i in range(4,8)]+[shoe()]
        f=unittest.mock.Mock(return_value=workbook([["TV","NEW"]]))
        rows,n,s=inv.confirmed_import(p,p,f)
        self.assertEqual((len(rows),n,s,f.call_count),(1,1,0,2))
    def test_large_delete_disagrees(self):
        p=[tech(i) for i in range(4,8)]
        f=unittest.mock.Mock(side_effect=[workbook([["TV","A"]]),workbook([["TV","B"]])])
        with self.assertRaises(ValueError):inv.confirmed_import(p,p,f)
    def test_empty_confirmed(self):
        p=[tech(),shoe()]
        f=unittest.mock.Mock(return_value=workbook())
        self.assertEqual(inv.confirmed_import(p,p,f),([],0,0))
        self.assertEqual(f.call_count,2)
    def test_retry_download(self):
        data=workbook()
        with patch.object(inv.urllib.request,"urlopen",side_effect=[OSError("test"),io.BytesIO(data)]) as fetch,patch.object(inv.time,"sleep"):
            self.assertEqual(inv.download_workbook(),data);self.assertEqual(fetch.call_count,2)
    def test_retry_exhausted(self):
        with patch.object(inv.urllib.request,"urlopen",side_effect=OSError("test")) as fetch,patch.object(inv.time,"sleep"):
            with self.assertRaises(RuntimeError):inv.download_workbook()
            self.assertEqual(fetch.call_count,3)

class FreshnessTests(unittest.TestCase):
    def test_added_product(self):
        rows=[tech(),tech(row=5,title="TV")]
        inv.mark_new(rows,[tech()],NOW)
        self.assertEqual([x["new"] for x in rows],[False,True])
    def test_duplicate_added(self):
        rows=[tech(row=4,gar="12HÓ"),tech(row=7)]
        inv.mark_new(rows,[tech(row=4)],NOW)
        self.assertEqual([x["new"] for x in rows],[True,False])
    def test_duplicate_identical_count(self):
        rows=[tech(row=4),tech(row=5)]
        inv.mark_new(rows,[tech()],NOW)
        self.assertEqual(sum(r["new"] for r in rows),1)
    def test_price_update_not_new(self):
        rows=[tech(price="10 000 Ft")]
        inv.mark_new(rows,[tech()],NOW)
        self.assertFalse(rows[0]["new"])
    def test_reorder_not_new(self):
        rows=[tech(row=100)]
        inv.mark_new(rows,[tech()],NOW)
        self.assertFalse(rows[0]["new"])
    def test_new_age_preserved(self):
        prev=[tech(new=True,new_since=(NOW-dt.timedelta(hours=23)).isoformat())]
        rows=[tech(row=5)]
        inv.mark_new(rows,prev,NOW)
        self.assertTrue(rows[0]["new"]);self.assertEqual(rows[0]["new_since"],prev[0]["new_since"])
    def test_24_hour_expiry(self):
        prev=[tech(new=True,new_since=(NOW-dt.timedelta(hours=24)).isoformat())]
        rows=[tech()]
        inv.mark_new(rows,prev,NOW)
        self.assertFalse(rows[0]["new"]);self.assertNotIn("new_since",rows[0])
    def test_sku_format_change(self):
        rows=[shoe(sku="dd1391100")]
        inv.mark_new(rows,[shoe()],NOW)
        self.assertFalse(rows[0]["new"])

class SearchTests(unittest.TestCase):
    def hit(self,model,host,sku="DD1391-100",path=None):
        return {"title":model+" "+sku,"link":"https://"+host+(path or "/p/"+sku)}
    def test_exact_sku(self):
        self.assertTrue(shoes.sku_match("DD1391-100","Nike DD1391 100"))
        self.assertFalse(shoes.sku_match("DD1391-100","Nike DD1391-101"))
    def test_official(self):
        result=shoes.choose("DD1391-100",[self.hit("Nike Dunk Low Retro","nike.com")])
        self.assertEqual(result["model"],"Nike Dunk Low Retro")
    def test_two_retailers(self):
        result=shoes.choose("DD1391-100",[self.hit("Nike Dunk Low Retro","one.example.com"),self.hit("Nike Dunk Low Retro","second.example.org")])
        self.assertEqual(result["model"],"Nike Dunk Low Retro")
    def test_single_retailer_rejected(self):
        self.assertIsNone(shoes.choose("DD1391-100",[self.hit("Nike Dunk Low Retro","shop.example.org")]))
    def test_same_site_rejected(self):
        self.assertIsNone(shoes.choose("DD1391-100",[self.hit("Nike Dunk Low Retro","a.example.org"),self.hit("Nike Dunk Low Retro","b.example.org")]))
    def test_search_page_rejected(self):
        self.assertIsNone(shoes.choose("DD1391-100",[self.hit("Nike Dunk Low Retro","nike.com",path="/search")]))
    def test_conflicting_official_rejected(self):
        self.assertIsNone(shoes.choose("DD1391-100",[self.hit("Nike Dunk Low Retro","nike.com"),self.hit("Nike Pegasus 42","nike.com")]))
    def test_official_priority(self):
        hits=[self.hit("Nike Pegasus 42","one.example.org"),self.hit("Nike Pegasus 42","second.example.com"),self.hit("Nike Dunk Low Retro","nike.com")]
        self.assertEqual(shoes.choose("DD1391-100",hits)["model"],"Nike Dunk Low Retro")
    def test_no_key(self):
        with patch.dict(os.environ,{"SERPAPI_KEY":"unused-existing-key"}),patch.object(shoes.urllib.request,"urlopen") as request:
            state=shoes.lookup_rows([shoe()],{},NOW,inv.safe_link)
            self.assertFalse(state["configured"]);self.assertEqual(state["count"],0);request.assert_not_called()
    def test_no_local_month_limit(self):
        with patch.object(shoes,"_legacy_search_token",return_value="mock"),patch.object(shoes.urllib.request,"urlopen") as request:
            request.return_value.__enter__.return_value.read.return_value=b'{"organic_results":[]}'
            state=shoes.lookup_rows([shoe()],{"shoe_lookup":{"month":"2026-12","count":150}},NOW,inv.safe_link)
            self.assertEqual(state["result"],"ok");self.assertEqual(state["count"],151)
            self.assertIsNone(state["limit"]);request.assert_called_once()
    def test_no_match_retries_next_sync(self):
        cache={shoes.compact("DD1391-100"):{"status":"no_match","checked":NOW.isoformat()}}
        with patch.object(shoes,"_legacy_search_token",return_value="mock"),patch.object(shoes.urllib.request,"urlopen") as request:
            request.return_value.__enter__.return_value.read.return_value=b'{"organic_results":[]}'
            state=shoes.lookup_rows([shoe()],{"shoe_lookup":{"cache":cache}},NOW+dt.timedelta(minutes=15),inv.safe_link)
            self.assertEqual(state["count"],1);request.assert_called_once()
    def test_global_cooldown_and_cache(self):
        rows=[shoe(),shoe(row=2,sku="XX1234-100"),shoe(row=3,sku="YY1234-100")]
        cache={shoes.compact("YY1234-100"):{"model":"Known shoe","url":"https://example.org/p"}}
        with patch.object(shoes,"_legacy_search_token",return_value="mock"),patch.object(shoes.urllib.request,"urlopen",side_effect=OSError("simulated")) as request:
            state=shoes.lookup_rows(rows,{"shoe_lookup":{"cache":cache}},NOW,inv.safe_link)
            self.assertEqual(request.call_count,1);self.assertEqual(state["result"],"error")
            self.assertEqual(rows[2]["model"],"Known shoe");self.assertEqual(state["pending"],2)
            state2=shoes.lookup_rows(rows,{"shoe_lookup":state},NOW+dt.timedelta(minutes=15),inv.safe_link)
            self.assertEqual(request.call_count,1);self.assertEqual(state2["result"],"cooldown")
    def test_match_preserves_existing_model(self):
        cache={shoes.compact("DD1391-100"):{"model":"Nike Dunk Low","url":"https://example.org/p"}}
        r=shoe(model="Nike Dunk Low Retro")
        with patch.object(shoes,"_legacy_search_token",return_value="mock"):
            state=shoes.lookup_rows([r],{"shoe_lookup":{"cache":cache}},NOW,inv.safe_link)
            self.assertEqual(r["model"],"Nike Dunk Low Retro");self.assertEqual(r["lookup_url"],"https://example.org/p");self.assertEqual(state["count"],0)

class ImageTests(unittest.TestCase):
    def test_structured_product_image(self):
        html='<script type="application/ld+json">{"@graph":[{"@type":"Organization","image":"/logo.png"},{"@type":"Product","image":[{"url":"/p.jpg"}]}]}</script><meta property="og:image" content="/other.jpg">'
        self.assertEqual(images.extract_image(html,"https://shop.example/p/1"),"https://shop.example/p.jpg")
    def test_og_and_unsafe(self):
        html='<meta property="og:image" content="javascript:alert(1)"><meta property="og:image" content="https://127.0.0.1/p.jpg"><meta name="twitter:image" content="//cdn.example/product.png">'
        self.assertEqual(images.extract_image(html,"https://shop.example/p"),"https://cdn.example/product.png")
        self.assertIsNone(images.extract_image('<meta property="og:image" content="/logo.png">',"https://shop.example/p"))
        self.assertIsNone(images.extract_image('<meta property="og:image" content="/product.png">',"https://shop.example/"))
    def test_cache_and_retry(self):
        rows=[tech(),shoe()]
        rows[0]["links"]=["https://shop.example/one"]
        rows[1]["links"]=["https://shop.example/two"]
        calls=[]
        def fetch(url):
            calls.append(url)
            return {"url":"https://cdn.example/one.png","source":url} if url.endswith("/one") else None
        state=images.enrich_images(rows,{}, {},NOW,fetch)
        self.assertEqual(state["found"],1);self.assertEqual(len(calls),2)
        self.assertEqual(rows[0]["image_url"],"https://cdn.example/one.png")
        self.assertNotIn("image_url",rows[1])
        second=[dict(x) for x in rows]
        state2=images.enrich_images(second,{"image_lookup":state},{},NOW+dt.timedelta(minutes=15),fetch)
        self.assertEqual(len(calls),2);self.assertEqual(state2["found"],1)
        second[0]["links"]=["https://shop.example/changed"]
        images.enrich_images(second,{"image_lookup":state2},{},NOW+dt.timedelta(minutes=30),fetch)
        self.assertNotIn("image_url",second[0])
    def test_existing_sku_fallback(self):
        row=shoe()
        cached={"cache":{"dd1391100":{"model":"Nike Dunk Low","url":"https://shop.example/sku"}}}
        state=images.enrich_images([row],{},cached,NOW,lambda u:{"url":"https://cdn.example/shoe.png","source":u})
        self.assertEqual(state["found"],1);self.assertEqual(row["image_source"],"https://shop.example/sku")
    def test_failure_does_not_break_import(self):
        row=tech();row["links"]=["https://shop.example/one"]
        def fail(url):raise OSError("network")
        state=images.enrich_images([row],{}, {},NOW,fail)
        self.assertEqual(state["found"],0);self.assertEqual(row["price"],"20 000 Ft")

class ProductLookupTests(unittest.TestCase):
    def hits(self,code="WW90T554DAE"):
        return [{"title":"Samsung "+code+" washing machine","link":"https://www.samsung.com/hu/product/"+code,"thumbnail":"https://cdn.example/photo.jpg"}]
    def quota(self,count=2):
        return {"count":count,"month":"2026-12"}
    def test_new_linkless_and_cached(self):
        row=tech(model="Samsung WW90T554DAE, 9KG",new=True)
        calls=[]
        def search(r,token):calls.append(r["model"]);return self.hits()
        q=self.quota()
        with patch.object(products,"_legacy_search_token",return_value="mock"):
            state=products.enrich_products([row],{},q,NOW,search,lambda u:None)
            self.assertEqual(q["count"],3);self.assertEqual(row["image_url"],"https://cdn.example/photo.jpg")
            self.assertIn("samsung.com",row["lookup_url"]);self.assertEqual(state["pending"],0)
            again=tech(model=row["model"])
            products.enrich_products([again],{"product_lookup":state},q,NOW+dt.timedelta(minutes=15),search,lambda u:None)
            self.assertEqual(len(calls),1);self.assertEqual(again["image_url"],row["image_url"])
    def test_exact_model_and_multiple_sources(self):
        row=tech(model="Samsung WW90T554DAE")
        self.assertEqual(products.choose(row,self.hits("WW90T554DAE2")),[])
        self.assertEqual(products.choose(row,[{"title":"WW90T554DAE","link":"https://one.example/p"}]),[])
        self.assertEqual(len(products.choose(row,[{"title":"WW90T554DAE","link":"https://one.example/p"},{"title":"WW90T554DAE","link":"https://two.example/p"}])),2)
    def test_quota_and_priority(self):
        old=tech(model="Samsung WW90T554DAE")
        new=tech(model="Samsung WW90T554DBE",new=True)
        calls=[]
        def search(r,token):calls.append(r["model"]);return []
        q=self.quota(149)
        with patch.object(products,"_legacy_search_token",return_value="mock"):
            products.enrich_products([old,new],{},q,NOW,search,lambda u:None)
        self.assertEqual(calls,[new["model"],old["model"]]);self.assertEqual(q["count"],151)
    def test_spaced_model_codes(self):
        row=tech(model="BAUKNECHT DBIF 93 LB X, 90CM")
        self.assertEqual(products.model_code(row),"DBIF 93 LB X")
        self.assertTrue(products.exact_code("DBIF 93 LB X","Bauknecht DBIF 93 LB X Dunstabzugshaube"))
        self.assertFalse(products.exact_code("DBIF 93 LB X","Bauknecht DBIF 93 LB XL"))
    def test_no_model_no_guess(self):
        row=tech(model="Generic 1500W 4L")
        self.assertEqual(products.model_code(row),"")
    def test_retry_next_sync_and_fair_order(self):
        a=tech(model="Samsung WW90T554DAE")
        b=tech(model="Samsung WW90T554DBE")
        calls=[]
        def search(r,token):calls.append(r["model"]);return []
        q=self.quota()
        with patch.object(products,"_legacy_search_token",return_value="mock"):
            state=products.enrich_products([a,b],{},q,NOW,search,lambda u:None,per_run=1)
            state=products.enrich_products([a,b],{"product_lookup":state},q,NOW+dt.timedelta(minutes=15),search,lambda u:None,per_run=1)
            products.enrich_products([a,b],{"product_lookup":state},q,NOW+dt.timedelta(minutes=30),search,lambda u:None,per_run=1)
        self.assertEqual(calls,[a["model"],b["model"],a["model"]])
    def test_retry_and_cooldown(self):
        row=tech(model="Samsung WW90T554DAE")
        q=self.quota()
        def fail(r,token):raise OSError("network")
        with patch.object(products,"_legacy_search_token",return_value="mock"):
            state=products.enrich_products([row],{},q,NOW,fail,lambda u:None)
            state2=products.enrich_products([row],{"product_lookup":state},q,NOW+dt.timedelta(minutes=15),fail,lambda u:None)
        self.assertEqual(q["count"],3);self.assertEqual(state2["result"],"cooldown")
    def test_descriptive_image_fallback(self):
        row=tech(model="Waterman Carene Marine Amber GT")
        hit={"title":"Waterman Carene Marine Amber GT pen","link":"https://shop.example/pen","original":"https://cdn.example/pen.jpg"}
        self.assertIsNone(products.choose_image(row,[hit]))
        self.assertIsNone(products.choose_image(row,[{**hit,"title":"Other generic pen"}]))
        with patch.object(products,"_legacy_search_token",return_value="mock"):
            products.enrich_products([row],{},self.quota(),NOW,image_search_fn=lambda r,t:[hit])
        self.assertNotIn("image_url",row)
    def test_quantity_is_not_model_code(self):
        row=tech(title="GUMIPÓK SZETT",model="12DB-OS, 40CM-80CM")
        self.assertEqual(products.model_code(row),"")
        self.assertTrue(images.reject_preview(row,"https://www.facebook.com/example"))
    def test_known_bad_source_not_reused(self):
        row=tech(title="AKKUS PORSZÍVÓ",model="G01, 21,6V, BONTATLAN,")
        row["links"]=["https://mirevaldo.com/ro/products/heissluftfritteuse"]
        self.assertEqual(images.sources(row,{}),[])
        products.apply(row,{"link":row["links"][0],"image_url":"https://cdn.example/airfryer.jpg"})
        self.assertNotIn("image_url",row)
    def test_generated_illustration_only_for_unlinked_item(self):
        row=tech(title="MUNKAVÉDELMI CIPŐ",model="CERVA YUWILL MF ESD, S1P SANDAL,")
        products.apply_generated(row)
        self.assertEqual(row["image_confidence"],"generated")
        self.assertTrue(products.complete(row))
        linked=tech(title=row["title"],model=row["model"])
        linked["links"]=["https://example.com/p"]
        products.apply_generated(linked)
        self.assertNotIn("image_url",linked)
    def test_existing_link_retained(self):
        row=tech(model="Samsung WW90T554DAE")
        row["links"]=["https://original.example/p"]
        with patch.object(products,"_legacy_search_token",return_value="mock"):
            products.enrich_products([row],{},self.quota(),NOW,lambda r,t:self.hits(),lambda u:None)
        self.assertEqual(row["links"],["https://original.example/p"]);self.assertIn("image_url",row)

if __name__=="__main__":
    unittest.main(verbosity=2)
