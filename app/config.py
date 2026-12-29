from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Config:
    bot_token: str = os.getenv('BOT_TOKEN', '').strip()
    owner_id: int = int(os.getenv('OWNER_ID', '0') or 0)
    manga_api_base_url: str = os.getenv('MANGA_API_BASE_URL', 'https://mangacore-engine-production.up.railway.app').rstrip('/')
    fareeqx_api_base_url: str = os.getenv('FAREEQX_API_BASE_URL', '').rstrip('/')
    request_timeout: int = int(os.getenv('REQUEST_TIMEOUT', '25') or 25)

config = Config()

SOURCES = {
    'atheertoon': 'AtheerToon',
    'lavascans': 'LavaScans',
    'mangalik': 'MangaLik',
    'fareeqx': 'FareeqX',
    'azora': 'Azora',
    'mangadar': 'MangaDar',
}
