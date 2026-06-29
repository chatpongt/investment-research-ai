"""
RSI Orchestrator — รันทั้งหมดในครั้งเดียว
ใช้กับ cron หรือรันด้วยมือ
"""
import sys, logging, argparse
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))
import config

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_DIR / 'orchestrator.log'),
        logging.StreamHandler(),
    ]
)
log = logging.getLogger(__name__)

def run_observe():
    log.info('--- Running OBSERVE pipeline ---')
    try:
        import daily_observe
        daily_observe.main()
        log.info('OBSERVE: done')
    except Exception as e:
        log.error(f'OBSERVE failed: {e}')

def run_youtube():
    log.info('--- Running YouTube monitor (legacy whisper+ollama) ---')
    try:
        import youtube_monitor
        youtube_monitor.main()
        log.info('YouTube legacy: done')
    except Exception as e:
        log.error(f'YouTube legacy failed: {e}')

def run_youtube_nlm(detect: bool = True, process: bool = False):
    log.info('--- Running YouTube NotebookLM pipeline ---')
    try:
        import youtube_nlm_pipeline as nlm
        if detect:
            nlm.detect_new_videos()
        if process:
            nlm.process_queue()
        log.info('YouTube NLM: done')
    except Exception as e:
        log.error(f'YouTube NLM failed: {e}')

def main():
    parser = argparse.ArgumentParser(description='RSI Cluster System Orchestrator')
    parser.add_argument('--observe',  action='store_true', help='Run daily OBSERVE only')
    parser.add_argument('--youtube',      action='store_true', help='Run legacy YouTube monitor (whisper+ollama)')
    parser.add_argument('--youtube-nlm',  action='store_true', help='Run YouTube NotebookLM pipeline (detect only)')
    parser.add_argument('--youtube-process', action='store_true', help='Process YouTube NLM queue')
    parser.add_argument('--all',          action='store_true', help='Run OBSERVE + YouTube detect')
    args = parser.parse_args()

    if not any([args.observe, args.youtube, args.youtube_nlm, args.youtube_process, args.all]):
        args.all = True
    
    log.info(f'=== RSI Orchestrator Start [{datetime.now().strftime("%Y-%m-%d %H:%M")}] ===')
    config.ensure_dirs()

    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set. Please add it to ~/RSI/.env')
        log.error('  1. ไปที่ https://www.notion.so/my-integrations')
        log.error('  2. สร้าง integration ใหม่')
        log.error('  3. เพิ่ม NOTION_TOKEN=xxx ใน ~/RSI/.env')
        sys.exit(1)
    
    if args.all or args.observe:
        run_observe()
    if args.all or args.youtube_nlm:
        run_youtube_nlm(detect=True, process=False)
    if args.youtube_process:
        run_youtube_nlm(detect=False, process=True)
    if args.youtube:
        run_youtube()
    
    log.info('=== RSI Orchestrator Done ===')

if __name__ == '__main__':
    main()
