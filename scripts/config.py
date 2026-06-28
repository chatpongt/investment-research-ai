import os
from pathlib import Path
from dotenv import load_dotenv

RSI_HOME = Path.home() / 'RSI'
load_dotenv(RSI_HOME / '.env')

# --- Notion ---
NOTION_TOKEN   = os.getenv('NOTION_TOKEN', '')
NOTION_VERSION = '2022-06-28'
DB_WATCHLIST   = '5e87650b3e7a4f78a6622f0802d184c4'
DB_DAILY_BRIEF = 'd7cc4f39de8c4be28656b363247fa26e'
DB_NEWS_LOG    = 'c70afb34e82647f5b9f2d3c0099e851d'
DB_VALUATION   = '6a3f1cb63eff4f70a081a9f669f275e6'
DB_OPPDAY_LOG  = '5074ab8387244a0292a5ed27c3b8367c'

# --- Ollama ---
OLLAMA_URL   = 'http://localhost:11434'
MODEL_FAST   = 'phi3:mini'
MODEL_MAIN   = 'qwen2.5:7b'
MODEL_REASON = 'deepseek-r1:7b'

# --- Whisper ---
WHISPER_CLI   = str(Path.home() / 'whisper.cpp/build/bin/whisper-cli')
WHISPER_MODEL = str(Path.home() / 'whisper.cpp/models/ggml-medium.bin')

# --- Paths ---
RAW_DIR      = RSI_HOME / 'data' / 'raw'
DOWNLOAD_DIR = RSI_HOME / 'data' / 'downloads'
CACHE_DIR    = RSI_HOME / 'data' / 'cache'
LOG_DIR      = RSI_HOME / 'logs'

# --- SET Watchlist ---
SET_WATCHLIST = [
    'PTT.BK', 'PTTEP.BK', 'PTTGC.BK',
    'AOT.BK', 'ADVANC.BK', 'TRUE.BK',
    'CPALL.BK', 'BDMS.BK', 'BH.BK',
    'BBL.BK', 'KBANK.BK', 'KTB.BK', 'SCB.BK', 'BAY.BK',
    'SCC.BK', 'EGCO.BK', 'GULF.BK', 'CPN.BK',
    '^SET',
]

# --- YouTube OppDay Watchlist ---
YOUTUBE_WATCHLIST = [
    {'url': 'https://www.youtube.com/@SETthailand',        'ticker': 'SET'},
    {'url': 'https://www.youtube.com/@BDMSInvestorRelations', 'ticker': 'BDMS.BK'},
    {'url': 'https://www.youtube.com/@PTTGroup',            'ticker': 'PTT.BK'},
    {'url': 'https://www.youtube.com/@KBANKofficial',       'ticker': 'KBANK.BK'},
    {'url': 'https://www.youtube.com/@FINNOMENAChannel',    'ticker': 'MACRO'},
]
