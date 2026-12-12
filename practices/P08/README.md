# P08: Redis kesh (cache-aside) va o'lchovlar

**Manba:** git commit `b3b5e2f`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Bo'sh xonalarni qidirishni Redis bilan tezlashtirish, natijani o'lchash va keshdagi eskirgan ma'lumot muammosini hal qilish.

## Nima qilindi
- `GET /stats` qo'shildi: qidiruvlar, DB so'rovlari, kesh hit va miss soni.
- `tools/measure.py`: 1000 ta qidiruv yuboradi va o'rtacha vaqt, p95, jami vaqt va `/stats` farqini chiqaradi.
- `hotel_booking/api_cache.py`: **cache-aside**. Avval Redis'dan so'raladi; topilmasa PostgreSQL'dan o'qiladi va nusxasi Redis'ga yoziladi.
  - Kalit: `availability:v{versiya}:{kirish}:{chiqish}`, TTL 30 soniya.
- **Eskirgan natija** muammosi: R7 bron qilingandan keyin ham 30 soniya davomida qidiruv R7 ni bo'sh deb ko'rsatgan.
- **Invalidatsiya:** har bir muvaffaqiyatli POST yoki DELETE `availability:version` ni oshiradi, shuning uchun eski kalitlar boshqa o'qilmaydi.
- Bron qilish hech qachon keshni o'qimaydi: haqiqat manbai PostgreSQL.
- `docs/adr-002-cache-availability.md` va `docs/cache-experiment.md`.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/api_cache.py`, `tools/measure.py`, `docs/adr-002-cache-availability.md`, `docs/cache-experiment.md`, `docker-compose.yml` (Redis)

## Natija va tekshiruvlar
- 17 ta tekshiruv o'tadi va `lint-imports` 3 kept.
- 1000 ta qidiruv: kesh 2000 ta DB so'rovini 2 taga tushirdi.
- O'rtacha vaqt va p95 2026-12-11 da qayta o'lchandi: keshsiz p95 13,1 ms, kesh bilan 2,1 ms. Bu raqamlar loyiha ildizidagi `docs/cache-experiment.md` da (bu papkada ular hali yo'q).

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P08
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

Docker kerak bo'lgan qismlar (API, PostgreSQL, Redis) uchun avval loyiha ildizidagi konteynerlarni to'xtating, chunki portlar bir xil. Bu versiyada PostgreSQL kompyuterning `5432` portini ishlatadi, shuning uchun u yerda boshqa PostgreSQL ishlayotgan bo'lsa, uni ham to'xtating:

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
P09 nihoyat poyga xatosini tuzatadi.
