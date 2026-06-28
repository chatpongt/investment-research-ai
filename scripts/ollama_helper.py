"""Ollama local LLM helper — ส่ง prompt, รับ response ฟรี"""
import requests
from config import OLLAMA_URL, MODEL_FAST, MODEL_MAIN

def generate(prompt: str, model: str = None, system: str = '', timeout: int = 120) -> str:
    model = model or MODEL_FAST
    r = requests.post(f'{OLLAMA_URL}/api/generate',
        json={'model': model, 'prompt': prompt, 'system': system, 'stream': False},
        timeout=timeout)
    r.raise_for_status()
    return r.json().get('response', '').strip()

def score_news(headline: str, summary: str = '') -> int:
    """ให้คะแนนข่าว 1-10 ว่าสำคัญแค่ไหนสำหรับนักลงทุนหุ้นไทย"""
    prompt = f"""Rate this Thai stock market news on importance for investors (1-10).
Reply with ONLY a single integer.

Headline: {headline}
{f'Summary: {summary}' if summary else ''}
Score:"""
    try:
        result = generate(prompt, model=MODEL_FAST)
        return int(''.join(filter(str.isdigit, result.split()[0])) or '5')
    except:
        return 5

def summarize_news(headline: str, body: str = '') -> str:
    """สรุปข่าวเป็น 2-3 ประโยคภาษาไทย"""
    prompt = f"""สรุปข่าวนี้เป็นภาษาไทย 2-3 ประโยค เน้นผลกระทบต่อนักลงทุน:

Headline: {headline}
{f'Body: {body[:1000]}' if body else ''}

สรุป:"""
    return generate(prompt, model=MODEL_MAIN)

def extract_oppday_points(transcript: str, ticker: str = '') -> dict:
    """ดึง key points จาก OppDay transcript"""
    prompt = f"""จาก transcript OppDay/นักลงทุนสัมพันธ์ของบริษัท {ticker} นี้
ดึงข้อมูลสำคัญออกมาในรูปแบบ:

KEY POINTS:
- [จุดสำคัญ 1]
- [จุดสำคัญ 2]

GUIDANCE:
- [guidance/เป้าหมายบริษัท]

FLAGS:
- [ประเด็นเสี่ยง หรือสิ่งผิดปกติ]

SENTIMENT: [Positive/Neutral/Negative/Mixed]

Transcript (ตัดสั้น):
{transcript[:3000]}

Output:"""
    raw = generate(prompt, model=MODEL_MAIN, timeout=180)
    result = {'key_points': '', 'guidance': '', 'flags': '', 'sentiment': 'Neutral'}
    section = None
    for line in raw.split('\n'):
        line = line.strip()
        if line.startswith('KEY POINTS:'): section = 'key_points'
        elif line.startswith('GUIDANCE:'): section = 'guidance'
        elif line.startswith('FLAGS:'): section = 'flags'
        elif line.startswith('SENTIMENT:'):
            val = line.replace('SENTIMENT:', '').strip()
            for s in ['Positive', 'Negative', 'Mixed', 'Neutral']:
                if s.lower() in val.lower():
                    result['sentiment'] = s
                    break
        elif line.startswith('-') and section:
            result[section] += line + '\n'
    return result

def is_running() -> bool:
    try:
        return requests.get(f'{OLLAMA_URL}/api/tags', timeout=5).status_code == 200
    except:
        return False
