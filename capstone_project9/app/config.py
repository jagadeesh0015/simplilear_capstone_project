import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / '.env')

JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', '')
if len(JWT_SECRET_KEY) < 32 or JWT_SECRET_KEY.startswith('replace-with-'):
    raise RuntimeError('Configure a private JWT_SECRET_KEY of at least 32 characters before starting NetPulse.')

JWT_ALGORITHM = 'HS256'
ACCESS_TOKEN_MINUTES = 30
CORS_ORIGINS = [
    origin.strip() for origin in os.getenv(
        'CORS_ORIGINS',
        'http://localhost:5173,http://127.0.0.1:5173,http://localhost:5176,http://127.0.0.1:5176',
    ).split(',') if origin.strip() and origin.strip() != '*'
]