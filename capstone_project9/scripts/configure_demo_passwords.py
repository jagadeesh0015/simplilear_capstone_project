from getpass import getpass

from dotenv import set_key

from scripts.init_secret import ENV_PATH
from scripts.seed_users import validate_passwords


def main() -> None:
    admin_password = getpass('Choose an admin demo password: ')
    if admin_password != getpass('Confirm the admin demo password: '):
        raise SystemExit('Admin passwords do not match; no changes made.')
    viewer_password = getpass('Choose a viewer demo password: ')
    if viewer_password != getpass('Confirm the viewer demo password: '):
        raise SystemExit('Viewer passwords do not match; no changes made.')
    try:
        validate_passwords(admin_password, viewer_password)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    set_key(str(ENV_PATH), 'DEMO_ADMIN_PASSWORD', admin_password)
    set_key(str(ENV_PATH), 'DEMO_VIEWER_PASSWORD', viewer_password)
    print('Demo passwords configured in the ignored local environment file.')


if __name__ == '__main__':
    main()