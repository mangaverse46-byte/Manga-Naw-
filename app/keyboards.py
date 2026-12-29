from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from .config import SOURCES

def source_keyboard() -> InlineKeyboardMarkup:
    rows=[]; row=[]
    for key, title in SOURCES.items():
        row.append(InlineKeyboardButton(text=title, callback_data=f'src:{key}'))
        if len(row)==2: rows.append(row); row=[]
    if row: rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)

def results_keyboard(items: list[dict], source: str) -> InlineKeyboardMarkup:
    rows=[]
    for i,item in enumerate(items[:10]):
        title=str(item.get('title') or item.get('name') or item.get('slug') or f'Manga {i+1}')[:55]
        rows.append([InlineKeyboardButton(text=title, callback_data=f'manga:{source}:{i}')])
    rows.append([InlineKeyboardButton(text='🔎 بحث جديد', callback_data='new_search')])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def chapter_keyboard(items: list[dict], source: str, manga_id: str) -> InlineKeyboardMarkup:
    rows=[]
    for i,item in enumerate(items[:30]):
        title=str(item.get('title') or item.get('number') or item.get('chapter') or f'Chapter {i+1}')[:48]
        rows.append([InlineKeyboardButton(text=title, callback_data=f'chapter:{source}:{manga_id}:{i}')])
    return InlineKeyboardMarkup(inline_keyboard=rows)
