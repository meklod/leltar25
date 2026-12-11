# Általános webes keresés (14.0)

A képmotor először a meglévő katalógusokat használja. Ha nincs ellenőrzött találat, a saját üzemeltetésű SearXNG általános keresőhöz fordul. Nincs szükség fizetős kereső-API-kulcsra, de futó, engedélyezett SearXNG szolgáltatásra igen. A GitHub Pages és a Supabase Edge Function önmagukban nem üzemeltetnek ilyen szervert.

## Aktiválás

1. Telepíts saját SearXNG példányt a hivatalos útmutató alapján: https://docs.searxng.org/admin/installation.html
2. Engedélyezd a JSON formátumot (`search.formats: [html, json]` a SearXNG settings.yml fájlban). Csak olyan keresőmotorokat használj, amelyek engedélyezik az adott automatizált használatot. HTTPS és hozzáférés-védelem javasolt; ne nyiss ellenőrizetlen publikus proxyt.
3. A Supabase Edge Functions Secrets felületén állítsd be a `LELTAR25_SEARXNG_URL` értékét a saját HTTPS alap-URL-re (a `/search` végződés nélkül). Ha a saját reverse proxy bearer tokent ellenőriz, `LELTAR25_SEARXNG_TOKEN` is beállítható. Ezeket ne tedd a GitHubra vagy a kliensoldalra.
4. Új, ellenőrzött webáruházak vagy gyártók hostnevei a `LELTAR25_SEARCH_PAGE_HOSTS`, kép-CDN hostnevei a `LELTAR25_SEARCH_IMAGE_HOSTS` titkos konfigurációhoz adhatók szóközzel vagy vesszővel elválasztva. Csak megbízható publikus hostneveket engedélyezz. A kereső által felfedezett ismeretlen hostnevek a naplóban jelennek meg, automatikusan nem kerülnek engedélyezésre.
5. A kereső a meglévő hitelesített belső tesztvégponton a `dry_run: true`, `web_search_test: true`, `test_id: <aktív termék azonosítója>` paraméterekkel ellenőrizhető. Ez nem ír a leltárba.

## Viselkedés

- Keresés a teljes és rövidített termékazonosító alapján (legfeljebb két kérés).
- A találati cím és URL csak előszűrés; a program a termékoldalt és a képet külön ellenőrzi a korábbi szabályokkal, robots.txt figyelembevételével.
- Ismeretlen vagy nem megfelelő oldalakra nem indít automatikus letöltést. Meglévő termékfotót nem cserél alacsonyabb megbízhatóságú találatra.
- Időtúllépés, hibás válasz vagy konfiguráció hiánya esetén a meglévő katalóguskeresés és az újrapróbálkozási sor megmarad.
- Csak termékazonosító kerül a keresőbe, nem a készletszám, ár vagy fiókadatok.

A csatlakozás telepítése nem jelenti azt, hogy a saját SearXNG szerver már rendelkezésre áll. Éles általános webkeresés csak a konfigurálás és a valódi végponttal végzett sikeres teszt után igazolt.
