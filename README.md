# LELTAR25 v4.0

Supabase is authoritative: Sivatagi12 (Munka). Tables `leltar25_products` and `leltar25_owners` use RLS. Public catalog reads active products only; authorized owners can add, edit and archive/restore. Google workbook and catalog-live.json are retained as migration backups; legacy import is disabled. Owner setup: create the owner's Auth user securely in the Supabase dashboard, then insert that user's UUID into leltar25_owners via the SQL editor. Never grant membership automatically to new signups. No secret/service-role key is stored in this repository. Images are managed manually by the owner; automated search API enrichment is retired.

## 4.1 Realtime
A private trigger increments public.leltar25_revision after any catalogue mutation. The public revision carries no product content, including archived content. Supabase Realtime notifies browsers; they fetch active rows through the existing RLS-protected REST API. Reconnect and foreground refresh recover missed events; 30-second fallback polling is used only while disconnected. No legacy Google or GitHub inventory sync.

## 4.2 Google sheet remains primary
Supabase Cron invokes leltar25-sheet-sync every minute; authenticated server-side import reconciles sheet rows transactionally. Existing manually added rows and archive decisions are retained. Removed sheet rows are hidden from public view. Realtime notifications are sent after changed rows. Legacy GitHub workflow no longer imports Google data. Image-search automation is disabled permanently unless deliberately reimplemented.

## Legacy automation retired
Supabase Cron is the only Google inventory scheduler. The old GitHub inventory and isolated test workflows are removed from .github/workflows; the code and historical snapshots remain available as backups. Web checks run only on code changes. External cron-job.org may be disabled in its own dashboard; its old GitHub dispatch targets no longer exist on main. SerpAPI is disabled in current sync and legacy search entry points ignore any existing API key. Existing images are retained. New images are added manually in the owner interface.
