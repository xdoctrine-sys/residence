# Debug Session: mobile-dashboard-responsive

- Status: OPEN
- Started: 2026-06-23
- Scope:
  - Dashboard mobile layout and responsive navigation
  - Dashboard tables/cards/forms/calendar responsiveness
  - Dashboard notification panel responsiveness
  - Dashboard route protection regression check
  - Public site visual isolation check

## Hypotheses
1. The current dashboard shell remains desktop-first, so the sidebar/topbar interaction and page paddings are not optimized for 360px-430px widths.
2. Some dashboard content areas still rely on desktop card/table structures, causing horizontal overflow or cramped actions on mobile.
3. FullCalendar is functionally correct but its surrounding layout and sibling panels are not constrained for mobile viewport behavior.
4. The notification alert panel uses desktop fixed dimensions and action layout, so it can obstruct content or overflow on small screens.
5. Route protection should still work, but the new mobile pass needs regression checks for anonymous, non-staff, and staff access on both pages and dashboard APIs.

## Evidence Log

- 2026-06-23 `390px` anonymous audit confirms `/dashboard/` redirects to `/dashboard/login/?next=/dashboard/`.
- 2026-06-23 `390px` non-staff audit confirms authenticated normal user reaches a `403` page rather than dashboard content.
- 2026-06-23 `390px` dashboard screenshots show the current mobile navigation is still a horizontal top nav, not a drawer/offcanvas.
- 2026-06-23 `390px` dashboard screenshots show the notification panel overlays too much content on home, bookings, calendar, and slides pages.
- 2026-06-23 `390px` calendar screenshot confirms horizontal calendar scrolling works, but the alert panel competes with visible calendar area.
- 2026-06-23 fix applied: custom mobile drawer/offcanvas added to the dashboard shell with overlay, close button, and auto-close on navigation links.
- 2026-06-23 fix applied: notification panel actions and sizing adjusted for small screens to behave like a bottom sheet and preserve content usability.
- 2026-06-23 fix applied: dashboard topbar/main paddings/buttons/cards tuned for mobile and tablet; settings/slides/bookings remain full-width and touch-friendly.
- 2026-06-23 verification passed with screenshots at `390px`, `768px`, and `1280px`, plus Django `check` and `test`.
