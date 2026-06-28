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
    log.info('--- Running YouTube monitor ---')
    try:
        import youtube_monitor
        youtube_monitor.main()
        log.info('YouTube: done')
    except Exception as e:
        log.error(f'YouTube failed: {e}')

def main():
    parser = argparse.ArgumentParser(description='RSI Cluster System Orchestrator')
    parser.add_argument('--observe',  action='store_true', help='Run daily OBSERVE only')
    parser.add_argument('--youtube',  action='store_true', help='Run YouTube monitor only')
    parser.add_argument('--all',      action='store_true', help='Run all pipelines')
    args = parser.parse_args()
    
    if not any([args.observe, args.youtube, args.all]):
        args.all = True   # default: รันทั้งหมด
    
    log.info(f'=== RSI Orchestrator Start [{datetime.now().strftime("%Y-%m-%d %H:%M")}] ===')
    
    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set. Please add it to ~/RSI/.env')
        log.error('  1. ไปที่ https://www.notion.so/my-integrations')
        log.error('  2. สร้าง integration ใหม่')
        log.error('  3. เพิ่ม NOTION_TOKEN=xxx ใน ~/RSI/.env')
        sys.exit(1)
    
    if args.all or args.observe:
        run_observe()
    if args.all or args.youtube:
        run_youtube()
    
    log.info('=== RSI Orchestrator Done ===')

if __name__ == '__main__':
    main()
