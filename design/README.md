# Bella's Hair Braiding: design (step 1 of 2)

Static, clickable mockups for approval before the build. They use the real brand files from
`Bellas-Brand-Package.zip` (copied, unaltered, into `assets/`).

## How to view

```bash
python3 -m http.server 8765 --directory design
```

Then open <http://localhost:8765/> for the design board. It shows every screen at 390 px and 1280 px.

| Screen | File |
|---|---|
| Public page (10 sections, booking form inside "How booking works") | `site.html` |
| Booking form with errors / thank-you screen | `site.html#errors`, `site.html#thanks` |
| Reviews section (hidden until real reviews exist) | `site.html?reviews` |
| Admin: sign in, reset password | `admin/login.html`, `admin/forgot.html` |
| Admin: booking requests | `admin/bookings.html` |
| Admin: services list, edit a service | `admin/services.html`, `admin/service-edit.html` |
| Admin: business details (contact, address, hours, socials) | `admin/business.html` |
| Admin: questions and reviews | `admin/content.html` |

## Checked so far (in the browser)

- No sideways scrolling on any screen at 360, 390, 768 and 1280 px.
- Every button, link and field is at least 44 px tall.
- The hero "Book now" button is visible without scrolling on a 390 × 844 phone.
- The header logo stays 200 px wide (240 px on desktop) with 1/8 clear space, even at 360 px.
- Only the five brand colours, plus white for button text, inputs and cards. Fraunces 600 and Nunito 400/700 only.
- Terracotta text appears only at 24 px or larger on off-white, and white-on-terracotta only at 28 px.
  Error messages are cocoa with a terracotta bar, not terracotta text.

## Design decisions to confirm

- **Header at 360 px.** The logo (200 px), its clear space, "Book now" and the menu button
  only just fit. The "Book now" text is 15 px below 400 px wide.
- **Floating WhatsApp button** is deep cocoa with a white icon, not WhatsApp green, to keep to the five brand colours.
- **Photo placeholders** use a dashed outline so they're easy to spot. Each label gives the size the final photo should be.
- **Draft copy** (service descriptions, FAQ answers, bio) has a "Draft" tag. The tags come off when the owner approves the text.
- **Admin reordering** uses up/down arrow buttons rather than drag-and-drop, so it works reliably by touch and keyboard.

## Placeholders still to replace

From the brief: `[PRICE]`, `[TIME]`, `[PHONE]`, `[CITY]`, `[ADDRESS]`, `[HOURS]`, `[OWNER NAME]`, `[REPLY TIME]`.

Added here, because the brief asks for these answers but has no content for them:
`[PARKING AND TRANSPORT]`, `[HAIR INCLUDED ANSWER]`, `[PAYMENT METHODS]`.

Reviews use `[REVIEW TEXT]` / `[FIRST NAME]` only in the hidden preview. The live section stays hidden until a real review exists.

## Proposed build stack (confirm with the owner's developer)

Django (Python) with PostgreSQL, server-rendered templates, and plain CSS/JS carried over from this design.
Django provides password hashing, sessions, CSRF protection and form validation out of the box.
The admin is custom pages in this design, not Django's built-in admin.
Email goes out through a transactional email service (for example Postmark or Resend), and the site can run on any host that runs Python and Postgres.
