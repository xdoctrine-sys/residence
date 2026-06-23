# Debug Session: booking-modal-pricing

- Status: OPEN
- Started: 2026-06-23
- Scope:
  - Public booking modal UX and multi-step flow
  - Public pricing API and per-date pricing
  - Dashboard special price management
  - Booking price snapshot persistence
  - Availability interaction with selected rooms count

## Hypotheses
1. The current public booking modal is rendered as a single-step layout, causing vertical overflow because calendar, summary, guest fields, and pricing are mounted together.
2. The current pricing calculation uses only `SiteSettings.price_per_night`, so there is no per-night seasonal override path in backend services or the public API.
3. The current public availability fetch does not fully react to the selected `rooms_count`, or the modal flow does not isolate that dependency clearly enough for users.
4. Dashboard lacks a dedicated special-price data model and CRUD surface, so owners cannot manage seasonal/date-based prices without code changes.
5. Existing booking persistence stores only a coarse price snapshot, so detailed per-night pricing would be lost unless a structured snapshot is added.

## Evidence Log

- Pending runtime audit of current public booking modal, price API, and related dashboard surfaces.
