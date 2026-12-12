# P07: HTTP API, OpenAPI shartnomasi va PostgreSQL

**Manba:** git commit `7c86489`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Ilovani tarmoq orqali ishlatiladigan qilish (FastAPI) va ma'lumotlarni xotiradan PostgreSQL'ga ko'chirish.

## Nima qilindi
- `hotel_booking/api.py` da uchta endpoint yozdik: `GET /rooms/availability`, `POST /reservations`, `DELETE /reservations/{id}`. API modullardan tashqarida turadi.
- `docs/openapi.yaml` (versiya 1.0.0): API shartnomasi. FastAPI o'zinikini emas, shu faylni beradi.
- Xatolar **RFC 9457 Problem Details** formatida (`application/problem+json`): `Unavailable` (409), `InvalidDates`, `UnknownRoom`, `InvalidRequest`, `NotFound`.
- Qidiruvda cursor pagination bor (`limit`, `after`, `next`).
- `docker-compose.yml` va `db/init.sql`: PostgreSQL 18. `PostgresRoomCatalog` va `PostgresReservationStore` yozildi.
- `test_api.py` da 4 ta HTTP testi: ular xotiradagi omborda ishlaydi, Docker talab qilmaydi.
- `docs/capacity.md`: sig'im hisobi. Eng yuqori yuklama sekundiga ~3,3 qidiruv va ~133 DB so'rovi.
- `docs/api-check.md`: jonli API ustida 7 ta so'rov va qayta ishga tushirishdan keyingi tekshiruv.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/api.py`, `docs/openapi.yaml`, `docker-compose.yml`, `db/init.sql`, `test_api.py`, `docs/capacity.md`, `docs/api-check.md`, `requirements.txt`

## Natija va tekshiruvlar
- 15 ta tekshiruv o'tadi (8 + 3 + 4) va `lint-imports` 3 kept.
- Demo 9 qator, `--race` hali 2 ta bron.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P07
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

Docker kerak bo'lgan qismlar (API, PostgreSQL) uchun avval loyiha ildizidagi konteynerlarni to'xtating, chunki portlar bir xil. Bu versiyada PostgreSQL kompyuterning `5432` portini ishlatadi, shuning uchun u yerda boshqa PostgreSQL ishlayotgan bo'lsa, uni ham to'xtating:

```bash
docker compose down
```

Keyin shu papkada ishga tushiring:

```bash
docker compose up -d --wait
```

```bash
python main.py
```

## Keyingi qadam
P08 qidiruvni Redis kesh bilan tezlashtiradi.
