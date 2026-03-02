# 📈 AI Investment Research Agent

วิเคราะห์หุ้นไทยอัตโนมัติด้วย LangGraph + Google Gemini AI

## Features
- วิเคราะห์หุ้นไทยครบ 5 มิติ: ธุรกิจ, จุดแข็ง, ความเสี่ยง, Valuation, คำแนะนำ
- Quick-select หุ้น SET50 ยอดนิยม
- Export รายงานเป็น .txt

## Setup

```bash
pip install -r requirements.txt
streamlit run app.py
```

ตั้งค่า Google API Key ใน `.streamlit/secrets.toml`:
```toml
GOOGLE_API_KEY = "your_google_api_key"
```
