# P01: Loyiha asosi (baseline)

**Manba:** bu papka `6e1dd56` commitida yozilgan (2026-12-11 da P01 brifi bo'yicha). P01 da kod yo'q, faqat reja.

## Maqsad
Kod yozishdan oldin kim uchun, nima kerak va nima kirmasligini aniq yozish. Shunda boshqa juftlik rejani tekshira oladi.

## Nima qilindi
- Brifdagi namuna loyiha bo'yicha reja yozildi: tashkilotchi Claire uchun konsert chiptalari ilovasi. Har bir konsertga 20 ta raqamsiz chipta, har bir mijozga bitta chipta, to'lov yo'q.
- `Scope.md`: odamlar (mijoz Alex, tashkilotchi Claire, yordamchi Daniel), ularning ehtiyojlari, 1-versiyaga nima kiradi va nima kirmaydi.
- `Requirements.md`: uchta harakat, ikkita qoida (B1: oxirgi chipta ortiqcha sotilmaydi; B2: takroriy bosish dublikat yaratmaydi) va uchta sifat talabi.
- `Context.md`: kontekst eskizi va modullarning vazifalari.
- `Glossary.md`: beshta biznes atamasi ("Confirmed" = saqlangan).
- `decisions/Decision-001-one-app-three-modules.md`: birinchi qaror, bitta ilova va uchta modul.
- `Tool-access.md`: haqiqiy kuzatuvlar asosidagi asboblar ro'yxati. `Diagnostic.md`: shaxsiy diagnostika.
- Pastdagi jadvalda P01 dagi har bir va'da mehmonxona loyihasida qayerda bajarilgani ko'rsatilgan. Masalan, B1 → R3 va exclusion constraint; B2 → `Idempotency-Key`.

## Hali qilinishi kerak (faqat siz qila olasiz)
- `Team.md`: sherigingiz va tekshiruvchilarning ismlari.
- `Peer-feedback.md`: darsda boshqa juftlikning fikri.
- `reflections/Abdurahmon.md`: o'z so'zlaringiz bilan qayta yozish.

---

# P01: project baseline for a concert ticket app

The written plan from the P01 workshop. It covers a fictional concert ticket app for organiser Claire: 20 unnumbered tickets per concert, one ticket per customer, no payment. There is no code; this folder is a plan another pair can check.

## Files

| P01 section | File | Status |
|---|---|---|
| 25 Diagnostic | [Diagnostic.md](Diagnostic.md) | Done (personal) |
| 26–28 People, needs, scope, unresolved policies | [Scope.md](Scope.md) | Drafted |
| 29–34 Three actions, two rules, three quality concerns, sold-out requirement | [Requirements.md](Requirements.md) | Drafted |
| 35–36 Context sketch and module jobs | [Context.md](Context.md) | Drafted |
| 37 Five business terms | [Glossary.md](Glossary.md) | Drafted |
| 38 Decision record (optional) | [decisions/Decision-001-one-app-three-modules.md](decisions/Decision-001-one-app-three-modules.md) | Done |
| 40 Tool-access checklist | [Tool-access.md](Tool-access.md) | Done, from real observations |
| 41 Team responsibilities | [Team.md](Team.md) | **Partner and checkers still to add** |
| 43–44 Peer feedback and limits | [Peer-feedback.md](Peer-feedback.md) | **Needs another pair in class** |
| 46 Individual reflection | [reflections/Abdurahmon.md](reflections/Abdurahmon.md) | Draft; rewrite in your own words |

## Final check (section 45): follow Alex through the plan

1. Alex appears in Scope (a customer who needs an honest result).
2. He books in F2 (Requirements). The result is saved as B42, Confirmed.
3. Context.md has both his request arrow and his result arrow.
4. "Confirmed" means "saved" in every file (Glossary).
5. Clicking again returns B42 (rule B2).
6. When Friday is full he sees Sold out and nothing is saved (rule B1).

## Review against the hotel project

The course moved from the ticket app to the hotel booking app in P03. Every promise made in this plan reappears there, and in the hotel project it was built and tested rather than only planned.

| P01 promise (ticket app) | Where the hotel project keeps it |
|---|---|
| B1 Capacity: never over-sell the last ticket | Requirement R3, "a room never has two Confirmed bookings on the same night" ([docs/requirements.md](../../docs/requirements.md)). The database enforces it with the `reservations_no_overlap` exclusion constraint ([db/init.sql](../../db/init.sql), [ADR-003](../../docs/adr-003-booking-concurrency.md)). Covered by `test_the_store_refuses_an_overlapping_save_even_without_the_pre_check`. |
| Last-ticket race (two overlapping requests) | Shown live with [tools/race_http.py](../../tools/race_http.py) and analysed in [docs/interleaving.md](../../docs/interleaving.md). |
| B2 No duplicate on a repeated click | The `Idempotency-Key` header: a retried booking returns the same reservation ([ADR-005](../../docs/adr-005-idempotent-booking.md)). |
| Q2 Recovery after a missing reply: check the saved status first | `GET /reservations/{id}` (requirement R5) and the "Reservation" tab in [frontend/](../../frontend/). |
| Q3 "Booking confirmed" is separate from "Email pending" | Requirement R6: a failed email keeps the booking Confirmed. Later, the transactional outbox sends the email after the commit ([ADR-004](../../docs/adr-004-notification-concurrency.md), [ADR-008](../../docs/adr-008-sagas-and-one-database.md), [docs/outbox-trace.md](../../docs/outbox-trace.md)). |
| Glossary: Confirmed means saved | [docs/contexts.md](../../docs/contexts.md): "Confirmed: the room is promised to this guest for these nights". |
| Decision 001: one app, three modules | [ADR-001, modular monolith](../../docs/adr-001-modular-monolith.md), with borders enforced by [test_architecture.py](../../test_architecture.py). |
| Unresolved policies (cancellation) | The hotel project answered its own version: cancelling keeps the record as Cancelled and frees the nights (R4). |
| Response time "to agree" | Measured later in [docs/capacity.md](../../docs/capacity.md) and [docs/cache-experiment.md](../../docs/cache-experiment.md) with [tools/measure.py](../../tools/measure.py). |
