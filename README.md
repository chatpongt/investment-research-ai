# RSI Cluster System

Automation สำหรับ Jon's RSI Cluster — ดึงข้อมูลตลาด, ติดตาม YouTube OppDay, เขียน Notion

## Pipelines

| Pipeline | Script | Schedule | Status |
|----------|--------|----------|--------|
| **OBSERVE** | `scripts/run_all.py --observe` | จ–ศ 08:30 | ✅ Production |
| **YouTube** | `scripts/youtube_nlm_pipeline.py` | จ–ศ 10:00 detect / manual process | ✅ NotebookLM (ใหม่) |
| **YouTube (legacy)** | `scripts/youtube_monitor.py` | — | ⚠️ Deprecated whisper+Ollama |

## Quick Start

```bash
pip install -r requirements.txt
cp .env.template .env                          # ใส่ NOTION_TOKEN
cp docs/notebooks.json.example data/cache/notebooks.json  # ใส่ notebook IDs

# OBSERVE (production)
python scripts/run_all.py --observe

# YouTube NotebookLM (แนะนำ)
python scripts/youtube_nlm_pipeline.py --detect          # cron: สแกนคลิปใหม่
python scripts/youtube_nlm_pipeline.py --process-queue   # manual: สรุป + เขียน Notion

# Legacy (whisper + Ollama — deprecated)
python scripts/run_all.py --youtube
```

## YouTube → NotebookLM → Notion

ดู workflow เต็มที่ [`docs/youtube-notebooklm-workflow.md`](docs/youtube-notebooklm-workflow.md)

1. `notebooklm login` + สร้าง 5 notebooks → บันทึก IDs ใน `data/cache/notebooks.json`
2. Cron detect: `python scripts/run_all.py --youtube-nlm`
3. Process queue: `python scripts/run_all.py --youtube-process`

## Requirements

- Python 3.11+
- `yt-dlp` (Homebrew)
- Notion integration token
- NotebookLM: `notebooklm-py` + `notebooklm login` (สำหรับ pipeline ใหม่)

## Cron

```cron
PATH=/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin
30 8 * * 1-5  cd ~/RSI && python3 scripts/run_all.py --observe >> ~/RSI/logs/cron_observe.log 2>&1
0 10 * * 1-5  cd ~/RSI && python3 scripts/run_all.py --youtube >> ~/RSI/logs/cron_youtube.log 2>&1
0 15 * * 1-5  cd ~/RSI && python3 scripts/run_all.py --youtube >> ~/RSI/logs/cron_youtube.log 2>&1
```

## License

Private — chatpongt