import os
import re
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from django.test import Client
from media_gallery.models import HomeSlide


def print_match(label, html, pattern):
    match = re.search(pattern, html, re.S)
    print(f"--- {label} ---")
    if not match:
        print("NO_MATCH")
        return
    print(match.group(0)[:1200].replace("\n", " "))


client = Client()
client.login(username="admin", password="Admin123!")

for path in [
    "/dashboard/login/",
    "/dashboard/settings/",
    "/dashboard/slides/add/",
    "/dashboard/calendar/",
]:
    response = client.get(path)
    html = response.content.decode()
    print(f"=== {path} [{response.status_code}] ===")
    print("HAS_DASHBOARD_CSS", "dashboard/dashboard.css" in html)
    print("HAS_DASHBOARD_FORM", "dashboard-form" in html)
    print_match("text input", html, r'<input[^>]+name="residence_name"[^>]*>')
    print_match("select", html, r'<select[^>]+name="booking_mode"[\s\S]*?</select>')
    print_match("textarea", html, r'<textarea[^>]+name="hero_subtitle"[\s\S]*?</textarea>')
    print_match("file input", html, r'<input[^>]+type="file"[^>]+name="image"[^>]*>')
    print_match("login username", html, r'<input[^>]+name="username"[^>]*>')
    print_match("login password", html, r'<input[^>]+name="password"[^>]*>')
    print_match("calendar start_date", html, r'<input[^>]+name="start_date"[^>]*>')

home = Client().get("/")
home_html = home.content.decode()
print("=== / [home] ===")
print("HAS_MEDIA_URL", "/media/home/slides/" in home_html)
slide = HomeSlide.objects.filter(is_active=True).order_by("sort_order", "id").first()
if slide and slide.image:
    media_path = Path("media") / slide.image.name
    print("FIRST_ACTIVE_SLIDE", slide.id, slide.title, slide.image.url, media_path.exists())
    print_match("home image", home_html, r'<img[^>]+src="/media/home/slides/[^"]+"[^>]*>')
