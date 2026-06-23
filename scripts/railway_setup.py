from __future__ import annotations

import subprocess
import sys


def run_step(*args: str) -> None:
    subprocess.run([sys.executable, *args], check=True)


def main() -> None:
    print('Running Railway setup...')
    run_step('manage.py', 'migrate', '--noinput')
    run_step('manage.py', 'collectstatic', '--noinput')
    run_step('manage.py', 'create_admin_from_env')
    print('Railway setup completed.')


if __name__ == '__main__':
    main()
