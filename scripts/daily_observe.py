"""
RSI Daily OBSERVE Pipeline
รันทุกเช้า 08:30 — ดึงราคา SET + ข่าว + Ollama summarize + เขียน Notion
"""
import sys, json, logging
from pathlib import Path
from datetime import date, datetime

import yfinance as yf

sys.path.insert(0, str(Path(__file__).parent))
import config, notion_helper as notion, ollama_helper as llm
from notion_helper import _title, _text, _select, _number, _date, _checkbox

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(levelname)s %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_DIR / 'daily_observe.log'),
        logging.StreamHandler(),
    ]
)
log = logging.getLogger(__name__)
TODAY = date.today().isoformat()

# ─── ดึงราคา SET ─────────────────────────────────────────
def fetch_prices() -> dict:
    log.info(f'Fetching {len(config.SET_WATCHLIST)} tickers...')
    results = {}
    for ticker in config.SET_WATCHLIST:
        try:
            t = yf.Ticker(ticker)
            hist = t.history(period='2d')
            if hist.empty:
                continue
            latest = hist.iloc[-1]
            prev   = hist.iloc[-2] if len(hist) >= 2 else hist.iloc[-1]
            pct    = ((latest['Close'] - prev['Close']) / prev['Close']) * 100
            results[ticker] = {
                'close': round(float(latest['Close']), 2),
                'change_pct': round(float(pct), 2),
                'volume': int(latest['Volume']),
            }
            log.info(f'  {ticker}: {results[ticker]["close"]} ({pct:+.2f}%)')
        except Exception as e:
            log.warning(f'  {ticker} failed: {e}')
    return results

# ─── หา Top Movers ────────────────────────────────────────
def get_top_movers(prices: dict, n: int = 5) -> tuple:
    stocks = {k: v for k, v in prices.items() if not k.startswith('^')}
    sorted_by_change = sorted(stocks.items(), key=lambda x: x[1]['change_pct'], reverse=True)
    gainers = sorted_by_change[:n]
    losers  = sorted_by_change[-n:]
    return gainers, losers

# ─── ดึงข่าวจาก yfinance ──────────────────────────────────
def fetch_news() -> list:
    log.info('Fetching news from Yahoo Finance...')
    all_news = []
    seen_titles = set()
    
    for ticker in config.SET_WATCHLIST[:10]:   # top 10 เท่านั้น ไม่หนัก
        try:
            t = yf.Ticker(ticker)
            news = t.news or []
            for item in news[:3]:
                title = item.get('title', '')
                if title and title not in seen_titles:
                    seen_titles.add(title)
                    all_news.append({
                        'ticker': ticker,
                        'title': title,
                        'url': item.get('link', ''),
                        'source': item.get('publisher', 'Other'),
                    })
        except Exception as e:
            log.warning(f'  news {ticker}: {e}')
    
    log.info(f'  Got {len(all_news)} news items')
    return all_news

# ─── Score + Summarize ข่าวด้วย Ollama ───────────────────
def process_news(news_items: list) -> list:
    if not llm.is_running():
        log.warning('Ollama not running — skipping LLM processing')
        return [{**n, 'score': 5, 'summary': n['title'], 'sentiment': 'Neutral'} for n in news_items]
    
    processed = []
    for item in news_items:
        try:
            score   = llm.score_news(item['title'])
            summary = llm.summarize_news(item['title']) if score >= 5 else item['title']
            
            # Sentiment จาก score
            sentiment = 'Positive' if score >= 7 else 'Negative' if score <= 3 else 'Neutral'
            
            processed.append({**item, 'score': score, 'summary': summary, 'sentiment': sentiment})
            log.info(f'  [{score}/10] {item["title"][:60]}...')
        except Exception as e:
            log.warning(f'  process news error: {e}')
            processed.append({**item, 'score': 5, 'summary': item['title'], 'sentiment': 'Neutral'})
    
    return sorted(processed, key=lambda x: x['score'], reverse=True)

# ─── เขียน RSI_News_Log ───────────────────────────────────
def write_news_log(processed_news: list):
    log.info(f'Writing {len(processed_news)} news to Notion RSI_News_Log...')
    for item in processed_news:
        try:
            notion.create_page(config.DB_NEWS_LOG, {
                'Headline':         _title(item['title']),
                'Ticker':           _text(item.get('ticker', '')),
                'Date':             _date(TODAY),
                'Importance_Score': _number(item['score']),
                'Sentiment':        _select(item['sentiment']),
                'Local_LLM_Summary':_text(item['summary']),
                'Send_to_Claude':   _checkbox(item['score'] >= 8),
                'Processed':        _checkbox(True),
                'URL':              {'url': item.get('url') or None},
                'Source':           _select('Other'),
            })
        except Exception as e:
            log.warning(f'  write news error: {e}')

# ─── เขียน RSI_Daily_Brief ───────────────────────────────
def write_daily_brief(prices: dict, processed_news: list, gainers: list, losers: list):
    set_data    = prices.get('^SET', {})
    set_index   = set_data.get('close', 0)
    set_change  = set_data.get('change_pct', 0)
    
    # mood จาก SET change
    if set_change > 1:    mood = 'Bullish'
    elif set_change < -1: mood = 'Bearish'
    elif abs(set_change) > 0.5: mood = 'Volatile'
    else:                 mood = 'Neutral'
    
    # alert level
    high_score_news = [n for n in processed_news if n['score'] >= 8]
    if len(high_score_news) >= 3 or abs(set_change) > 2:
        alert = 'High'
    elif high_score_news or abs(set_change) > 1:
        alert = 'Watch'
    else:
        alert = 'Normal'
    
    # routing signal
    routing = 'Both' if alert == 'High' else 'ORIENT' if alert == 'Watch' else 'None'
    
    # top movers text
    g_text = ', '.join([f'{t}({v["change_pct"]:+.1f}%)' for t,v in gainers])
    l_text = ', '.join([f'{t}({v["change_pct"]:+.1f}%)' for t,v in losers])
    top_movers = f'Up: {g_text} | Down: {l_text}'
    
    # key news
    key_news = '\n'.join([f'[{n["score"]}] {n["title"][:100]}' for n in processed_news[:5]])
    
    # OBSERVE summary
    summary_prompt = f"""สรุป OBSERVE Daily Brief สำหรับ SET วันที่ {TODAY}:
SET Index: {set_index:.2f} ({set_change:+.2f}%)
Top Gainers: {g_text}
Top Losers: {l_text}
High-Priority News: {len(high_score_news)} items

เขียนสรุป 3-4 ประโยค ภาษาไทย สำหรับนักลงทุน:"""
    
    obs_summary = llm.generate(summary_prompt, model=config.MODEL_MAIN) if llm.is_running() else f'SET {set_index:.2f} ({set_change:+.2f}%)'
    
    try:
        notion.create_page(config.DB_DAILY_BRIEF, {
            'Date':            _title(TODAY),
            'SET_Index':       _number(set_index),
            'SET_Change_Pct':  _number(set_change),
            'Market_Mood':     _select(mood),
            'Top_Movers':      _text(top_movers),
            'Key_News':        _text(key_news),
            'OBSERVE_Summary': _text(obs_summary),
            'Routing_Signal':  _select(routing),
            'Alert_Level':     _select(alert),
        }, obs_summary)
        log.info(f'Daily Brief written: SET={set_index:.2f} ({set_change:+.2f}%) Mood={mood} Alert={alert} Routing={routing}')
    except Exception as e:
        log.error(f'write daily brief error: {e}')

# ─── Main ────────────────────────────────────────────────
def main():
    log.info('=== RSI Daily OBSERVE Start ===')
    
    if not config.NOTION_TOKEN:
        log.error('NOTION_TOKEN not set in ~/RSI/.env — aborting')
        sys.exit(1)
    
    prices   = fetch_prices()
    news     = fetch_news()
    processed = process_news(news)
    gainers, losers = get_top_movers(prices)
    
    write_news_log(processed)
    write_daily_brief(prices, processed, gainers, losers)
    
    # บันทึก CSV
    import pandas as pd
    df = pd.DataFrame([{
        'ticker': k,
        'close': v['close'],
        'change_pct': v['change_pct'],
        'volume': v['volume'],
        'date': TODAY,
    } for k, v in prices.items()])
    csv_path = config.RAW_DIR / f'SET_{TODAY.replace("-","")}.csv'
    df.to_csv(csv_path, index=False)
    
    log.info(f'CSV saved: {csv_path}')
    log.info('=== RSI Daily OBSERVE Done ===')

if __name__ == '__main__':
    main()
