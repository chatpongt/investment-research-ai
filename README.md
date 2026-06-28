# RSI Cluster System

Automation สำหรับ Jon's RSI Cluster — ดึงข้อมูลตลาด, ติดตาม YouTube OppDay, เขียน Notion

## Pipelines

| Pipeline | Script | Schedule | Status |
|----------|--------|----------|--------|
| **OBSERVE** | `scripts/run_all.py --observe` | จ–ศ 08:30 | ✅ Production |
| **YouTube** | `scripts/youtube_monitor.py` | จ–ศ 10:00, 15:00 | 🔄 Refactoring → NotebookLM |

## Quick Start

```bash
cp .env.template .env   # ใส่ NOTION_TOKEN
cd ~/RSI
python3 scripts/run_all.py --observe
python3 scripts/run_all.py --youtube   # legacy (whisper+ollama) — จะถูกแทนที่
```

## Planned: YouTube → NotebookLM → Notion

ดู workflow เต็มที่ [`docs/youtube-notebooklm-workflow.md`](docs/youtube-notebooklm-workflow.md)

- Detect คลิปใหม่ (yt-dlp) — เก็บ
- Transcribe/summarize — ย้ายไป **NotebookLM** (เลิก whisper + Ollama)
- Export → Notion RSI_OppDay_Log — เก็บ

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