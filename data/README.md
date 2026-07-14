# Data Directory

This directory is for small checked-in samples and dictionaries only.

Keep:
- `wecom_audit_sample.json`
- `city_words.txt`, `truck_words.txt`, `goods_words.txt`, `site_words.txt`
- small model or training fixtures that are intentionally reviewed

Do not commit:
- SQLite databases, WAL/SHM files, backups, Celery schedules
- WeCom callback/sync state
- AI caches, generated model outputs, fastText binaries
- audit/replay/simulation reports and JSONL rows

Runtime state now writes to `data/runtime/` by default. Historical files in `data/`
are still read as a compatibility fallback, but new code should use
`app.core.paths.runtime_data_path()`.
