"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

django_application = get_wsgi_application()


def application(environ, start_response):
    # Railway healthcheck. Answered before Django's host check, because Railway
    # calls it with its own Host header.
    if environ.get('PATH_INFO') != '/healthz':
        return django_application(environ, start_response)

    from django.db import connection

    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        status, body = '200 OK', b'ok'
    except Exception:
        status, body = '503 Service Unavailable', b'database unavailable'
    finally:
        connection.close()
    start_response(status, [
        ('Content-Type', 'text/plain'),
        ('Content-Length', str(len(body))),
        ('Cache-Control', 'no-store'),
    ])
    return [body]
