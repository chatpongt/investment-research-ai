"""Notion API helper — เขียน/อ่าน databases ผ่าน REST API"""
import requests
from config import NOTION_TOKEN, NOTION_VERSION

HEADERS = {
    'Authorization': f'Bearer {NOTION_TOKEN}',
    'Content-Type': 'application/json',
    'Notion-Version': NOTION_VERSION,
}

def _text(value: str) -> dict:
    return {'rich_text': [{'type': 'text', 'text': {'content': str(value)[:2000]}}]}

def _title(value: str) -> dict:
    return {'title': [{'type': 'text', 'text': {'content': str(value)[:500]}}]}

def _select(value: str) -> dict:
    return {'select': {'name': value}}

def _number(value) -> dict:
    return {'number': float(value) if value is not None else None}

def _date(value: str) -> dict:
    return {'date': {'start': value}}

def _checkbox(value: bool) -> dict:
    return {'checkbox': bool(value)}

def _url(value: str) -> dict:
    return {'url': str(value)} if value else {'url': None}

def create_page(database_id: str, properties: dict, body_text: str = '') -> dict:
    url = 'https://api.notion.com/v1/pages'
    payload = {'parent': {'database_id': database_id}, 'properties': properties}
    if body_text:
        payload['children'] = [{
            'object': 'block', 'type': 'paragraph',
            'paragraph': {'rich_text': [{'type': 'text',
                'text': {'content': body_text[:2000]}}]}
        }]
    r = requests.post(url, json=payload, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()

def query_database(database_id: str, filter_obj=None, page_size=50) -> list:
    url = f'https://api.notion.com/v1/databases/{database_id}/query'
    body = {'page_size': page_size}
    if filter_obj:
        body['filter'] = filter_obj
    r = requests.post(url, json=body, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json().get('results', [])
