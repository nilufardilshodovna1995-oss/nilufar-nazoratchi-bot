# Nilufar Turk Tili — Nazoratchi Bot

Telegram guruhidagi 10–20 o‘quvchi uchun boshlang‘ich ishlaydigan nazorat bot.

## Hozirgi funksiyalar
- O‘quvchilarni /start orqali ro‘yxatga olish
- O‘qituvchi /newhw orqali vazifa e’lon qilishi
- Javob kaliti kiritilgan testlarni avtomatik tekshirish
- Yozma javoblarni qabul qilish va o‘qituvchiga tekshiruv uchun yuborish
- /attendance orqali davomat tugmasi ochish
- O‘quvchining shaxsiy natijasi va reyting
- /report orqali umumiy hisobot

## Muhim cheklov
Bot A/B/C kabi javob kaliti mavjud bo‘lgan testlarni avtomatik baholaydi. Erkin yozma ish, rasm yoki audio topshiriqlarni ishonchli baholash uchun alohida AI xizmati va baholash mezonlari kerak; ushbu boshlang‘ich versiyada ular o‘qituvchi tasdig‘iga yuboriladi. Bu noto‘g‘ri avtomatik baholashning oldini oladi.

## O‘rnatish
1. Telegramda @BotFather ga kiring va `/newbot` yuboring.
2. Bot nomi: `Nilufar Turk Tili Nazoratchi`
3. Username yarating (masalan, `NilufarTurkNazoratBot`, band bo‘lmasa).
4. BotFather bergan tokenni hech kimga yubormang. Uni serverdagi `BOT_TOKEN` maxfiy o‘zgaruvchisiga qo‘ying.
5. `ADMIN_IDS` ga o‘qituvchining Telegram raqamli ID sini yozing.
6. Python 3.11+ o‘rnating va:
   `pip install -r requirements.txt`
7. `.env.example` dan `.env` nusxa oling, qiymatlarni kiriting.
8. `python bot.py` bilan ishga tushiring.

## Telegram sozlamasi
- Botni guruhga qo‘shing.
- BotFather orqali `/setprivacy` -> botni tanlang -> `Disable` qiling, agar bot guruhdagi oddiy xabarlarni kuzatishi kerak bo‘lsa.
- Botga kerakli ruxsatlarni bering. Bu botda vazifa javoblari shaxsiy chatda yuboriladi.
- O‘quvchilar botni avval shaxsiy chatda `/start` bilan ishga tushirishi kerak.

## O‘qituvchi buyruqlari
- `/newhw Grammatika 1 | 1–10-mashqlarni bajaring | 2026-12-10 20:00 | 1A 2B 3C 4A | 10`
- `/attendance 2026-12-08`
- `/report`
- `/grade 123456789 8.5 Yaxshi, lekin zamon qo‘shimchalariga e’tibor bering.`

## O‘quvchi buyruqlari
- `/start`
- `/submit 1 1A 2B 3C 4A`
- Menyudan vazifalar, davomat, natija va reyting.

## Xavfsizlik
- Bot tokenini chatga yoki ommaviy guruhga yubormang.
- `.env` faylini GitHub’ga joylamang.
- Hozircha ma’lumotlar SQLite faylida saqlanadi; doimiy server diskiga ega hostingda ishlating.
