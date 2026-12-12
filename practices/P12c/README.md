# P12c: Outbox, booking saga va version vector'lar

**Manba:** git commit `b45a53a`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Biz boshqarmaydigan tizimlar (karta kompaniyasi, email) bilan ishni oxiriga yetkazish: xat yo'qolmasin, pul ilinib qolmasin va parallel tahrirlar ko'rinib tursin.

## Nima qilindi
**1. Transactional outbox** (`notifications/outbox.py`, `broker.py`, `email_service.py`):
- Avval muammoni isbotladik: P10 ilovasi `kill -9` bo'lsa, bron saqlanadi, lekin xat abadiy yo'qoladi.
- Bron tasdiqlangan **o'sha tranzaksiyada** `outbox` jadvaliga `BookingConfirmed` yozuvi qo'shiladi.
- Relay (`FOR UPDATE SKIP LOCKED`) yozuvni Redis Stream broker'ga yuboradi va keyin "sent" deb belgilaydi.
- Email xizmati `emails(note_id PRIMARY KEY)` tufayli idempotent: xat kamida bir marta yetkaziladi, lekin bir marta yuboriladi.

**2. Booking saga** (`api_saga.py`, `CardCompany`, `FrontDesk`):
- 2PC olib tashlandi. Bron endi uchta mahalliy commit:
  1. **Pending** hold. Exclusion constraint Pending'ni ham hisoblaydi.
  2. Karta kompaniyasida `charge` (`c-R<n>`, idempotent).
  3. **Confirm**, yoki **release** + `refund` (`r-R<n>`).
- Holat `saga_runs` da saqlanadi. Ilova o'lsa, ishga tushganda `resume_unfinished()` tugatadi.
- Refund imkonsiz bo'lsa (karta yopiq), run **stuck** bo'ladi va "in-tray" ro'yxatiga tushadi: pulni odam qaytaradi.

**3. Version vector'lar** (`reservations/versions.py`, `PUT /reservations/{id}/special-request`):
- Eski versiya bilan tahrir → `409 VersionStale`.
- Parallel tahrir → `409 EditClash`. Ikkinchi tahrir yo'qolmaydi, `clashes` jadvalida saqlanadi.

**Hujjatlar:** `docs/outbox-trace.md`, `docs/saga-trace.md`, `docs/clash-report.md`, `docs/adr-008-sagas-and-one-database.md` (ADR-007 "Superseded"). Kontrakt 1.6.0.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/api_saga.py`, `hotel_booking/notifications/{outbox,broker,email_service}.py`, `hotel_booking/reservations/versions.py`, `test_outbox.py`, `test_saga.py`, `test_versions.py`, `docs/adr-008-sagas-and-one-database.md`

## Natija va tekshiruvlar
- 48 ta test o'tadi (ular orasida 3 ta arxitektura testi bor) va `lint-imports` 3 kept.
- **E'tibor bering:** bu papkadagi demo bronlarda `Booked R101` deb chiqaradi. 2026-12-11 dagi ko'rib chiqishda bu R2 talabiga moslab `Accepted R101` ga tuzatilgan. Tuzatilgan versiya loyiha ildizida.
- Loyiha ildizi (hozirgi versiya) bu holatga yana quyidagilarni qo'shgan: veb frontend, README, 49-test, hujjatlardagi tuzatishlar va 2026-12-11 dagi jonli qayta tekshiruvlar.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P12c
python -m unittest discover -p 'test_*.py'
```

```bash
lint-imports
```

```bash
python main.py --demo
```

```bash
python main.py --race
```

Docker kerak bo'lgan qismlar (API, PostgreSQL, replika, payments, Redis, broker) uchun avval loyiha ildizidagi konteynerlarni to'xtating, chunki portlar bir xil:

```bash
docker compose down
```

Keyin shu papkada ishga tushiring:

```bash
docker compose up -d --wait
```

Bu versiyada asosiy baza `15432` portda, ilova esa sukut bo'yicha `5432` ga ulanadi. Shuning uchun portni ko'rsatib ishga tushiring:

```bash
HOTEL_DB_PORT=15432 python main.py
```

## Keyingi qadam
Bu oxirgi amaliyot. Hozirgi ishlaydigan loyiha repozitoriy ildizida.
