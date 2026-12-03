import os
import secrets
from pathlib import Path

from dotenv import dotenv_values

ENV_PATH = Path(__file__).resolve().parents[1] / '.env'


def main() -> None:
    configured = os.environ.get('JWT_SECRET_KEY') or dotenv_values(ENV_PATH).get('JWT_SECRET_KEY')
    if configured:
        if len(configured) < 32 or configured.startswith('replace-with-'):
            raise SystemExit('Replace the placeholder JWT_SECRET_KEY with a private value of at least 32 characters.')
        print('A signing secret is already configured; no changes made.')
        return
    if ENV_PATH.exists() and 'JWT_SECRET_KEY' in dotenv_values(ENV_PATH):
        raise SystemExit('JWT_SECRET_KEY is present but empty; set it locally before continuing.')
    descriptor = os.open(ENV_PATH, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(descriptor, 'a', encoding='utf-8') as env_file:
        env_file.write(f'\nJWT_SECRET_KEY={secrets.token_urlsafe(48)}\n')
    print('A private local signing secret has been configured.')


if __name__ == '__main__':
    main()