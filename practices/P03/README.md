# P03: Dizayn (UML) va birinchi ishlaydigan dastur

**Manba:** git commit `e4ebf4c`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Kod yozishdan oldin mehmonxona bron qilish tizimini UML'da loyihalash, keyin uni bitta Python faylida yozish va ikki marta bron qilish xatosini (race condition) o'z ko'zimiz bilan ko'rish.

## Nima qilindi
- `docs/requirements.md` da R1–R5 talablarini yozdik. Har bir talabda tekshiriladigan misol bor (masalan "Maya R7 ni 12–14 noyabrga oladi → Accepted R101").
- `docs/diagrams.drawio` da to'rtta UML diagramma chizdik: use case, class, sequence (bron qilish), activity (bron qilish).
- `hotel_booking.py` ni yozdik. Unda `DateRange`, `Reservation`, `ReservationStore`, `EmailSender` va `BookingService` klasslari bor.
- Sanalar **yarim ochiq oraliq** sifatida ishlaydi: chiqish kuni tun hisoblanmaydi. Shuning uchun Maya 12–14 da tursa, Nora 14–16 ni ola oladi.
- `--demo` 9 qator chiqaradi: qidirish, uchta bron, noto'g'ri sana, bekor qilish va yuborilgan xatlar soni.
- `--race` ikki thread'ni bir vaqtda R7 ga yuboradi: **ikkalasi ham Accepted oladi** va R7 da 2 ta Confirmed bron paydo bo'ladi.
- `docs/design-notes.md` da metodlar nega o'sha klasslarda yashashini, activity diagramma bo'yicha uchta izni va poyga xatosining sababini ("tekshir, keyin bajar") yozdik.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking.py`, `docs/requirements.md`, `docs/diagrams.drawio`, `docs/design-notes.md`

## Natija va tekshiruvlar
- Testlar hali yo'q (ular P04 da qo'shiladi).
- `python hotel_booking.py --demo`: kutilgan 9 qator, aynan bir xil.
- `python hotel_booking.py --race`: `Confirmed reservations for R7 on 12-14 Nov: 2`, ya'ni xato bor (ataylab ko'rsatilgan).

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P03
python hotel_booking.py --demo
```

```bash
python hotel_booking.py --race
```

## Keyingi qadam
Poyga xatosi P09 gacha qoladi. P04 kodni tartibga soladi, lekin xatoni tuzatmaydi.
