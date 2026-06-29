# YouTube → NotebookLM → Notion Workflow

> **Status:** Implemented (2026-06-29) — `scripts/youtube_nlm_pipeline.py`  
> **Decision:** เลิก local transcribe (whisper.cpp + Ollama) ใช้ NotebookLM แทน

## ปัญหาของ pipeline เดิม

| จุด | ปัญหา |
|-----|--------|
| Audio 96K mp3 | คุณภาพต่ำ |
| whisper `medium` + `-l auto` | ภาษาไทย/ศัพท์การเงินพลาดบ่อย |
| Ollama `qwen2.5:7b` | สรุปจาก transcript ผิด → Notion ไม่น่าเชื่อถือ |
| คลิปยาว 40–80 MB | transcribe 5–12 นาที/คลิป |

## เป้าหมายใหม่

1. **Routine check** คลิปใหม่จาก 5 channels
2. **โยน YouTube URL** เข้า NotebookLM (ไม่ดาวน์โหลด mp3)
3. **ดึง structured output** → เขียน Notion `RSI_OppDay_Log`

## Architecture

```mermaid
flowchart TB
  subgraph detect ["① Detect (RSI cron)"]
    C1[สแกน 5 YouTube channels<br/>จ-ศ 10:00 / 15:00]
    C2[เทียบ seen_videos.json]
    C3[คลิปใหม่ → Queue]
    C1 --> C2 --> C3
  end

  subgraph nlm ["② NotebookLM (notebooklm-py)"]
    N1[source add YouTube URL]
    N2[รอ index เสร็จ]
    N3[ask / generate report]
    N1 --> N2 --> N3
  end

  subgraph notion ["③ Notion"]
    W1[parse JSON / report]
    W2[RSI_OppDay_Log]
    W1 --> W2
  end

  C3 --> N1
  N3 --> W1
```

## สิ่งที่เก็บ / ลบ

| Component | Action |
|-----------|--------|
| `get_recent_videos()` + `seen_videos.json` | **เก็บ** |
| `write_oppday()` + Notion DB | **เก็บ** |
| `download_audio()` + whisper + Ollama | **ลบ** (phase 2) |
| OBSERVE pipeline | **ไม่แตะ** |

## Notebook mapping

| Ticker | Channel | Notebook (สร้างครั้งเดียว) |
|--------|---------|---------------------------|
| SET | @SETthailand | `RSI-SET-OppDay` |
| BDMS.BK | @BDMSInvestorRelations | `RSI-BDMS` |
| PTT.BK | @PTTGroup | `RSI-PTT` |
| KBANK.BK | @KBANKofficial | `RSI-KBANK` |
| MACRO | @FINNOMENAChannel | `RSI-MACRO` |

เก็บ notebook ID ใน `config.py` หรือ `~/.rsi/notebooks.json`

## โหมด A: Semi-auto (แนะนำเริ่มต้น)

```mermaid
sequenceDiagram
  participant Cron as RSI Cron
  participant Queue as new_videos.json
  participant You as User / Stream Deck
  participant NLM as NotebookLM
  participant Notion as Notion

  Cron->>Cron: yt-dlp สแกนคลิปใหม่
  Cron->>Queue: บันทึก url, title, ticker
  You->>NLM: youtube_nlm_pipeline.py --process-queue
  loop แต่ละคลิป
    NLM->>NLM: source add URL
    NLM->>NLM: poll index complete
    NLM->>NLM: ask structured prompt
    NLM->>Notion: write_oppday()
  end
```

```bash
# Detect only (cron)
python3 scripts/youtube_nlm_pipeline.py --detect

# Process queue (manual / Stream Deck)
python3 scripts/youtube_nlm_pipeline.py --process-queue

# Single clip
python3 scripts/youtube_nlm_pipeline.py \
  --url "https://youtube.com/watch?v=VIDEO_ID" \
  --ticker MACRO
```

## โหมด B: Full auto

Cron เรียก `--detect --process` ในครั้งเดียว — ไม่ต้องกดรัน

ข้อควรระวัง: auth หมดอายุ, rate limit, index ช้าคลิปยาว

## NotebookLM commands (notebooklm-py v0.3.4)

```bash
# One-time setup
notebooklm login
notebooklm auth check --test
notebooklm create "RSI-MACRO"
notebooklm use <notebook_id>

# Per video
notebooklm source add "https://youtube.com/watch?v=VIDEO_ID"
notebooklm ask "จาก source ล่าสุด สรุปเป็น JSON: key_points, guidance, flags, sentiment"
```

## Extraction prompt (มาตรฐาน)

```
จาก source ล่าสุดที่เพิ่งเพิ่ม สรุปสำหรับนักลงทุนหุ้นไทย
ตอบ JSON เท่านั้น ไม่มี markdown:
{
  "key_points": "bullet 5-8 ข้อ",
  "guidance": "forward guidance ถ้ามี หรือ empty string",
  "flags": "risk/catalyst",
  "sentiment": "Bullish|Neutral|Bearish"
}
```

## Notion fields (ไม่เปลี่ยน)

| Field | Source |
|-------|--------|
| Title | YouTube metadata |
| Ticker | watchlist config |
| Event_Date | upload_date |
| YouTube_URL | url |
| Key_Points | NLM JSON |
| Guidance | NLM JSON |
| Flags | NLM JSON |
| Sentiment | NLM JSON |
| Processed | true |

## Queue file schema

`data/queue/new_videos.json`:

```json
[
  {
    "id": "0kbvlVIT-wg",
    "url": "https://youtube.com/watch?v=0kbvlVIT-wg",
    "title": "...",
    "ticker": "MACRO",
    "detected_at": "2026-06-28T08:00:00+07:00",
    "status": "pending"
  }
]
```

`status`: `pending` → `processing` → `done` | `failed`

## Prerequisites

| Item | Command / note |
|------|----------------|
| notebooklm-py | `uv tool install "notebooklm-py[browser]"` |
| Google auth | `notebooklm login` (refresh ทุก 1–2 สัปดาห์) |
| NOTION_TOKEN | `~/RSI/.env` |
| yt-dlp PATH | cron มี `/opt/homebrew/bin` |

## Implementation checklist

- [x] `scripts/youtube_nlm_pipeline.py` — detect + queue + NLM + Notion
- [x] `config.py` — `NLM_EXTRACT_PROMPT`, `notebooks.json`
- [x] Refactor `youtube_monitor.py` — `write_oppday()` รองรับ NotebookLM
- [ ] Update cron — semi-auto หรือ full auto
- [ ] `notebooklm login` on Mac
- [ ] สร้าง 5 notebooks + บันทึก IDs
- [ ] Stream Deck / shortcut สำหรับ `--process-queue`

## Changelog

| Date | Change |
|------|--------|
| 2026-06-28 | Initial design — pivot จาก whisper+Ollama → NotebookLM |
| 2026-06-28 | ทดสอบ local pipeline — คุณภาพ transcript ไม่พอ, ตัดสินใจเปลี่ยนทิศทาง |