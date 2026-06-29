"""
YouTube → NotebookLM → Notion pipeline
Detect new OppDay clips, queue them, summarize via notebooklm CLI, write Notion.
"""
import argparse
import json
import logging
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import config
from youtube_monitor import (
    get_recent_videos,
    get_video_info,
    load_seen,
    save_seen,
    write_oppday,
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_DIR / 'youtube_nlm.log'),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

VALID_SENTIMENTS = {'Bullish', 'Neutral', 'Bearish'}


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')


def load_queue() -> list:
    if not config.QUEUE_FILE.exists():
        return []
    try:
        return json.loads(config.QUEUE_FILE.read_text(encoding='utf-8'))
    except json.JSONDecodeError:
        log.warning('Queue file corrupt — resetting')
        return []


def save_queue(queue: list):
    config.QUEUE_DIR.mkdir(parents=True, exist_ok=True)
    config.QUEUE_FILE.write_text(
        json.dumps(queue, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )


def _queue_ids(queue: list) -> set:
    return {item['id'] for item in queue if item.get('id')}


def detect_new_videos(max_per_channel: int = 5) -> int:
    config.ensure_dirs()
    seen = load_seen()
    queue = load_queue()
    queued_ids = _queue_ids(queue)
    added = 0

    for entry in config.YOUTUBE_WATCHLIST:
        channel_url = entry.get('url', '')
        ticker = entry.get('ticker', 'UNKNOWN')
        log.info('Scanning %s (%s)', channel_url, ticker)

        for video in get_recent_videos(channel_url, max_videos=max_per_channel):
            vid_id = video.get('id', '')
            if not vid_id or vid_id in seen or vid_id in queued_ids:
                continue

            queue.append({
                'id': vid_id,
                'url': video['url'],
                'title': video.get('title', ''),
                'ticker': ticker,
                'upload_date': video.get('upload_date', ''),
                'detected_at': _now_iso(),
                'status': 'pending',
            })
            queued_ids.add(vid_id)
            added += 1
            log.info('Queued: %s', video.get('title', vid_id)[:80])

    save_queue(queue)
    log.info('Detect done — %d new video(s) queued', added)
    return added


def _run_notebooklm(args: list, timeout: int = 300) -> subprocess.CompletedProcess:
    cmd = ['notebooklm', *args]
    log.debug('Running: %s', ' '.join(cmd))
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def notebooklm_available() -> bool:
    try:
        result = subprocess.run(
            ['notebooklm', '--version'],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def parse_nlm_json(text: str) -> dict:
    if not text:
        return {}

    cleaned = text.strip()
    if cleaned.startswith('```'):
        cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned)
        cleaned = re.sub(r'\s*```$', '', cleaned)

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    match = re.search(r'\{.*\}', cleaned, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return {
        'key_points': cleaned[:2000],
        'guidance': '',
        'flags': '',
        'sentiment': 'Neutral',
    }


def normalize_points(raw: dict) -> dict:
    sentiment = raw.get('sentiment', 'Neutral')
    if sentiment not in VALID_SENTIMENTS:
        sentiment = 'Neutral'
    return {
        'key_points': str(raw.get('key_points', ''))[:2000],
        'guidance': str(raw.get('guidance', ''))[:1000],
        'flags': str(raw.get('flags', ''))[:1000],
        'sentiment': sentiment,
    }


def summarize_with_notebooklm(video_url: str, ticker: str) -> dict:
    notebook_ids = config.load_notebook_ids()
    notebook_id = notebook_ids.get(ticker)
    if not notebook_id:
        raise RuntimeError(
            f'No NotebookLM ID for ticker {ticker}. '
            f'Add it to {config.NOTEBOOKS_FILE}'
        )

    use = _run_notebooklm(['use', notebook_id], timeout=60)
    if use.returncode != 0:
        raise RuntimeError(f'notebooklm use failed: {use.stderr or use.stdout}')

    add = _run_notebooklm(['source', 'add', video_url], timeout=120)
    if add.returncode != 0:
        raise RuntimeError(f'notebooklm source add failed: {add.stderr or add.stdout}')

    ask = _run_notebooklm(['ask', config.NLM_EXTRACT_PROMPT], timeout=600)
    if ask.returncode != 0:
        raise RuntimeError(f'notebooklm ask failed: {ask.stderr or ask.stdout}')

    return normalize_points(parse_nlm_json(ask.stdout))


def _update_queue_item(queue: list, vid_id: str, **fields):
    for item in queue:
        if item.get('id') == vid_id:
            item.update(fields)
            break
    save_queue(queue)


def process_video_item(item: dict) -> bool:
    vid_id = item.get('id', '')
    ticker = item.get('ticker', 'UNKNOWN')
    url = item.get('url', '')
    title = item.get('title', vid_id)

    if not url:
        log.error('Missing URL for %s', vid_id)
        return False

    log.info('Processing: %s (%s)', title[:80], ticker)
    _update_queue_item(load_queue(), vid_id, status='processing')

    try:
        video = {
            'id': vid_id,
            'title': title,
            'url': url,
            'duration': item.get('duration', 0),
            'upload_date': item.get('upload_date', ''),
        }
        if not video['upload_date']:
            info = get_video_info(url)
            if info:
                video.update(info)

        points = summarize_with_notebooklm(url, ticker)
        write_oppday(video, ticker, points, transcript_path=None)

        seen = load_seen()
        seen.add(vid_id)
        save_seen(seen)
        _update_queue_item(load_queue(), vid_id, status='done', processed_at=_now_iso())
        return True
    except Exception as exc:
        log.error('Failed %s: %s', vid_id, exc)
        _update_queue_item(
            load_queue(),
            vid_id,
            status='failed',
            error=str(exc)[:500],
            failed_at=_now_iso(),
        )
        return False


def process_queue(limit: int | None = None) -> int:
    config.ensure_dirs()
    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set')
        sys.exit(1)
    if not notebooklm_available():
        log.error('notebooklm CLI not found. Install: uv tool install "notebooklm-py[browser]"')
        sys.exit(1)

    queue = load_queue()
    pending = [item for item in queue if item.get('status') == 'pending']
    if limit is not None:
        pending = pending[:limit]

    if not pending:
        log.info('Queue empty — nothing to process')
        return 0

    done = sum(1 for item in pending if process_video_item(item))
    log.info('Processed %d/%d queued video(s)', done, len(pending))
    return done


def process_url(url: str, ticker: str) -> bool:
    config.ensure_dirs()
    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set')
        sys.exit(1)
    if not notebooklm_available():
        log.error('notebooklm CLI not found')
        sys.exit(1)

    video = get_video_info(url)
    if not video:
        log.error('Could not fetch video info for %s', url)
        return False

    item = {
        'id': video['id'],
        'url': video['url'],
        'title': video.get('title', ''),
        'ticker': ticker,
        'upload_date': video.get('upload_date', ''),
        'detected_at': _now_iso(),
        'status': 'pending',
        'duration': video.get('duration', 0),
    }
    return process_video_item(item)


def main():
    parser = argparse.ArgumentParser(description='YouTube → NotebookLM → Notion pipeline')
    parser.add_argument('--detect', action='store_true', help='Scan channels and queue new videos')
    parser.add_argument('--process-queue', action='store_true', help='Process pending queue items')
    parser.add_argument('--process', action='store_true', help='Alias for --process-queue')
    parser.add_argument('--url', help='Process a single YouTube URL')
    parser.add_argument('--ticker', default='MACRO', help='Ticker for --url mode')
    parser.add_argument('--limit', type=int, help='Max queue items to process')
    args = parser.parse_args()

    if args.url:
        ok = process_url(args.url, args.ticker)
        sys.exit(0 if ok else 1)

    ran = False
    if args.detect:
        detect_new_videos()
        ran = True
    if args.process_queue or args.process:
        process_queue(limit=args.limit)
        ran = True

    if not ran:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()