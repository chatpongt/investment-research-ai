"""
RSI YouTube OppDay Monitor
ตรวจหาคลิปใหม่ → ดาวน์โหลด audio → whisper transcribe → Ollama extract → Notion
"""
import sys, json, subprocess, logging, hashlib
from pathlib import Path
from typing import Optional
from datetime import date, datetime

sys.path.insert(0, str(Path(__file__).parent))
import config, notion_helper as notion, ollama_helper as llm
from notion_helper import _title, _text, _select, _number, _date, _checkbox, _url

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_DIR / 'youtube_monitor.log'),
        logging.StreamHandler(),
    ]
)
log = logging.getLogger(__name__)
SEEN_FILE = config.CACHE_DIR / 'seen_videos.json'

# ─── Cache: ไม่ process คลิปซ้ำ ──────────────────────────
def load_seen() -> set:
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return set()

def save_seen(seen: set):
    SEEN_FILE.write_text(json.dumps(list(seen)))

# ─── ดึง video list จาก channel ──────────────────────────
def get_recent_videos(channel_url: str, max_videos: int = 5) -> list:
    cmd = [
        'yt-dlp',
        '--dump-json', '--flat-playlist',
        '--playlist-end', str(max_videos),
        '--no-warnings', '--quiet',
        channel_url,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        videos = []
        for line in result.stdout.strip().split('\n'):
            if not line.strip():
                continue
            try:
                info = json.loads(line)
                videos.append({
                    'id':       info.get('id', ''),
                    'title':    info.get('title', ''),
                    'url':      f'https://youtube.com/watch?v={info.get("id","")}',
                    'duration': info.get('duration', 0),
                    'upload_date': info.get('upload_date', ''),
                })
            except:
                pass
        return videos
    except subprocess.TimeoutExpired:
        log.warning(f'yt-dlp timeout for {channel_url}')
        return []
    except Exception as e:
        log.warning(f'get_recent_videos error: {e}')
        return []

# ─── เพิ่ม video จาก URL โดยตรง ──────────────────────────
def get_video_info(video_url: str) -> dict:
    cmd = ['yt-dlp', '--dump-json', '--no-warnings', '--quiet', video_url]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        info = json.loads(result.stdout.strip())
        return {
            'id':       info.get('id', ''),
            'title':    info.get('title', ''),
            'url':      video_url,
            'duration': info.get('duration', 0),
            'upload_date': info.get('upload_date', ''),
        }
    except Exception as e:
        log.warning(f'get_video_info error: {e}')
        return {}

# ─── Download audio ───────────────────────────────────────
def download_audio(video_url: str, video_id: str) -> Path:
    output_path = config.DOWNLOAD_DIR / f'{video_id}.%(ext)s'
    mp3_path    = config.DOWNLOAD_DIR / f'{video_id}.mp3'
    
    if mp3_path.exists():
        log.info(f'  Audio already exists: {mp3_path}')
        return mp3_path
    
    cmd = [
        'yt-dlp',
        '-x', '--audio-format', 'mp3',
        '--audio-quality', '96K',
        '--no-warnings', '--quiet',
        '-o', str(output_path),
        video_url,
    ]
    log.info(f'  Downloading audio: {video_url}')
    result = subprocess.run(cmd, timeout=600)
    
    if result.returncode != 0:
        raise RuntimeError(f'yt-dlp failed for {video_url}')
    
    # หา file ที่ download มา
    for f in config.DOWNLOAD_DIR.glob(f'{video_id}.*'):
        return f
    raise FileNotFoundError(f'Downloaded file not found for {video_id}')

# ─── Transcribe ด้วย whisper.cpp ─────────────────────────
def transcribe(audio_path: Path) -> str:
    txt_path = audio_path.with_suffix('.txt')
    
    if txt_path.exists():
        log.info(f'  Transcript exists: {txt_path}')
        return txt_path.read_text(encoding='utf-8')
    
    cmd = [
        config.WHISPER_CLI,
        '-m', config.WHISPER_MODEL,
        '-f', str(audio_path),
        '-l', 'auto',
        '--output-txt',
        '-of', str(audio_path.with_suffix('')),
    ]
    log.info(f'  Transcribing: {audio_path.name}')
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    
    if txt_path.exists():
        return txt_path.read_text(encoding='utf-8')
    
    # fallback: ลอง .txt ที่ whisper สร้าง
    fallback = Path(str(audio_path) + '.txt')
    if fallback.exists():
        return fallback.read_text(encoding='utf-8')
    
    raise RuntimeError(f'Transcript not found after whisper for {audio_path}')

# ─── เขียน Notion RSI_OppDay_Log ──────────────────────────
def write_oppday(video: dict, ticker: str, points: dict, transcript_path: Optional[Path] = None):
    upload_date = video.get('upload_date', '')
    event_date  = f'{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:8]}' if len(upload_date) == 8 else date.today().isoformat()
    duration_min = round(video.get('duration', 0) / 60, 1)
    
    try:
        notion.create_page(config.DB_OPPDAY_LOG, {
            'Title':            _title(video['title']),
            'Ticker':           _text(ticker),
            'Event_Date':       _date(event_date),
            'Event_Type':       _select('OppDay'),
            'YouTube_URL':      _url(video['url']),
            'Duration_Min':     _number(duration_min),
            'Transcript_Path':  _text(str(transcript_path) if transcript_path else 'notebooklm'),
            'Key_Points':       _text(points.get('key_points', '')[:2000]),
            'Guidance':         _text(points.get('guidance', '')[:1000]),
            'Flags':            _text(points.get('flags', '')[:1000]),
            'Sentiment':        _select(points.get('sentiment', 'Neutral')),
            'Processed':        _checkbox(True),
            'Notebooklm_Ready': _checkbox(True),
        })
        log.info(f'  Written to Notion: {video["title"][:60]}')
    except Exception as e:
        log.error(f'  Notion write error: {e}')

# ─── Process one video ────────────────────────────────────
def process_video(video: dict, ticker: str, seen: set) -> bool:
    vid_id = video['id']
    if vid_id in seen:
        log.info(f'  Skip (already processed): {vid_id}')
        return False
    
    log.info(f'Processing: {video["title"][:60]}')
    try:
        audio_path   = download_audio(video['url'], vid_id)
        transcript   = transcribe(audio_path)
        
        # บันทึก transcript
        txt_out = config.DOWNLOAD_DIR / f'{vid_id}_transcript.txt'
        txt_out.write_text(transcript, encoding='utf-8')
        
        points = llm.extract_oppday_points(transcript, ticker) if llm.is_running() else {
            'key_points': 'Ollama not running — manual review needed',
            'guidance': '', 'flags': '', 'sentiment': 'Neutral'
        }
        
        write_oppday(video, ticker, points, txt_out)
        return True
    except Exception as e:
        log.error(f'  process_video error: {e}')
        return False

# ─── Main ────────────────────────────────────────────────
def process_url(url: str, ticker: str = 'UNKNOWN'):
    """Process video URL โดยตรง (เรียกใช้ด้วยมือ)"""
    log.info(f'=== Manual process: {url} ===')
    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set')
        return
    seen   = load_seen()
    config.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    video  = get_video_info(url)
    if video:
        if process_video(video, ticker, seen):
            seen.add(video['id'])
            save_seen(seen)
    log.info('Done.')

def main():
    log.info('=== RSI YouTube Monitor Start ===')
    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set in ~/RSI/.env — aborting')
        sys.exit(1)
    
    if not config.YOUTUBE_WATCHLIST:
        log.info('YOUTUBE_WATCHLIST is empty — add channels in config.py')
        return
    
    seen = load_seen()
    config.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    new_count = 0
    
    for entry in config.YOUTUBE_WATCHLIST:
        channel_url = entry.get('url', '')
        ticker      = entry.get('ticker', 'UNKNOWN')
        log.info(f'Checking channel: {channel_url} ({ticker})')
        
        videos = get_recent_videos(channel_url)
        for video in videos:
            if process_video(video, ticker, seen):
                seen.add(video['id'])
                save_seen(seen)
                new_count += 1
    
    log.info(f'=== Done. Processed {new_count} new videos ===')

if __name__ == '__main__':
    if len(sys.argv) >= 2:
        # python youtube_monitor.py URL TICKER
        url    = sys.argv[1]
        ticker = sys.argv[2] if len(sys.argv) >= 3 else 'UNKNOWN'
        process_url(url, ticker)
    else:
        main()
