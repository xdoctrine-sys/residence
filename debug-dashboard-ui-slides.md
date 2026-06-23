# Debug Session: dashboard-ui-slides

- Status: OPEN
- Started: 2026-06-23
- Scope:
  - Dashboard forms still render with raw browser styles
  - Home slides preview/listing and public homepage media rendering
  - Dashboard booking notifications with looping sound + acknowledge flow

## Hypotheses

1. The rendered dashboard pages are not loading a strong global dashboard CSS fallback, so browser default form controls override Tailwind-only widget classes.
2. Some form fields are rendered through template paths or widgets that bypass the intended Tailwind classes, especially file/select/date inputs and clearable file controls.
3. The public homepage is not using active `HomeSlide` media correctly, or media URLs/files are not being served/resolved in development.
4. Slide uploads may save in the database but fail at template/runtime because the page still falls back to gradient placeholders or misses the proper `slide.image.url` branch.
5. Continuous dashboard sound alerts require a separate runtime polling/acknowledgement layer; current Web Push setup alone cannot satisfy the requested Talabat-like behavior.

## Evidence Log

- 2026-06-23 runtime HTML inspection confirms dashboard widget classes are present on rendered inputs.
- 2026-06-23 runtime HTML inspection confirms `dashboard/dashboard.css` is not linked on dashboard pages.
- 2026-06-23 runtime HTML inspection confirms dashboard forms do not include a `dashboard-form` wrapper.
- 2026-06-23 runtime HTML inspection confirms homepage HTML includes `/media/home/slides/...` image URLs for active slides.
- 2026-06-23 runtime HTML inspection confirms the first active slide image file exists on disk under `media/home/slides/...`.
- 2026-06-23 template discovery confirms only one `templates/dashboard/base.html` exists in the repository, plus one public `templates/base.html`.
- 2026-06-23 Django template settings confirm `TEMPLATES["DIRS"] = [BASE_DIR / "templates"]`, so the dashboard should resolve from the project-level templates directory.

## Next Steps

1. Inspect rendered HTML for dashboard form controls and linked CSS assets.
2. Inspect runtime slide data, media file existence, and homepage rendered markup.
3. Apply minimal, evidence-based UI/runtime fixes.
4. Re-verify rendered output and notification flow.
