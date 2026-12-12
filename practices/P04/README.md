# P04: Refaktoring, SOLID va birinchi testlar

**Manba:** git commit `dd6db3f`. Bu papka loyihaning shu dars oxiridagi holatining nusxasi (`md/` brif fayllarisiz).

## Maqsad
Xatti-harakatni o'zgartirmasdan kodning tuzilishini yaxshilash: bitta faylni modullarga bo'lish, abstraksiyalar (`Protocol`) ajratish va xatti-harakatni testlar bilan qulflash.

## Nima qilindi
- Avval P03 xatti-harakatini 6 ta test bilan "qulfladik", keyin kodni ko'chirdik.
- `hotel_booking.py` ni modullarga bo'ldik: `domain.py`, `stores.py`, `notifications.py`, `booking.py` va kirish nuqtasi `main.py`.
- **DIP** (Dependency Inversion) buzilishini tuzatdik: `BookingService` endi aniq klasslarga emas, `ReservationStore` va `NotificationSender` `Protocol`lariga bog'liq.
- **OCP** (Open/Closed) buzilishini tuzatdik: SMS qo'shish uchun `BookingService` ni o'zgartirish shart emas, yangi `SmsNotificationSender` yetarli.
- **R6** talabini qo'shdik: xat yuborilmasa ham bron saqlanadi va `Accepted R101` hamda `notification_failed=True` qaytadi.
- Yana 2 ta test qo'shdik (R6 va SMS), jami 8 ta.

## Asosiy yangi yoki o'zgargan fayllar
`hotel_booking/` (domain, stores, notifications, booking), `main.py`, `test_booking_service.py`

## Natija va tekshiruvlar
- 8 ta test o'tadi.
- Demo P03 dagi 9 qatorni aynan beradi.
- `--race` hali ham 2 ta bron chiqaradi: refaktoring xatoni tuzatmaydi, bu kutilgan natija.

Tekshiruvlar 2026-12-12 da shu papkaning o'zida qayta ishga tushirildi.

## Qanday ishga tushiriladi
Loyiha ildizidagi `venv` dan foydalaning (Python 3.12).

```bash
cd practices/P04
python -m unittest discover -p 'test_*.py'
```

```bash
python main.py --demo
```

```bash
python main.py --race
```

## Keyingi qadam
P05 da sifat talablari va domen chegaralari yoziladi (kod o'zgarmaydi).
