# 📦 Parcel — Buyurtmalarni kuzatish tizimi

Mijozlar tracking raqam orqali buyurtmasini kuzatadi. Administrator buyurtma yaratadi va kuryerga topshiradi.
Kuryer Telegram guruhida tugma orqali qabul qiladi yoki rad etadi. Mijozga har bir o'zgarish haqida Telegram xabar boradi.

**Texnologiyalar:** React + Vite + Tailwind (frontend) · FastAPI + SQLAlchemy + Aiogram 3 + PostgreSQL (backend)
**Joylash:** Netlify (frontend) · Render (backend + baza) · GitHub (kod)

```
parcel-tracking-bot/
├── backend/            FastAPI, bot, modellar, alembic, testlar
│   ├── app/ (main.py, config.py, database.py, models/, schemas/, routers/, services/, bot/, utils/)
│   ├── alembic/        baza migratsiyalari
│   ├── tests/          pytest testlari
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/           React ilovasi (src/pages, components, layouts, services, context, hooks)
├── render.yaml         Render sozlamasi
├── .env.example        Barcha muhit o'zgaruvchilari
└── README.md
```

> **Muhim:** bu loyiha kodi internetsiz muhitda yozilgan. Paketlar o'rnatilmagani uchun testlar va `npm run build` bu yerda **ishga tushirilmagan**.
> Pastdagi 15-bo'limda o'zingizning kompyuteringizda ularni ishga tushirish buyruqlari bor — birinchi navbatda shuni bajaring.

---

## 1. Python o'rnatish
1. https://www.python.org/downloads/ ga kiring va **Python 3.12** ni yuklab oling.
2. O'rnatishda **"Add python.exe to PATH"** katakchasini belgilang.
3. Tekshirish (CMD yoki PowerShell):
```
python --version
```

## 2. Node.js o'rnatish
1. https://nodejs.org dan **LTS (20 yoki 22)** versiyasini yuklab o'rnating.
2. Tekshirish:
```
node --version
npm --version
```

## 3. Telegram bot yaratish (BotFather)
1. Telegramda **@BotFather** ni oching → `/newbot` yozing.
2. Bot nomi va username (oxiri `bot` bilan tugashi kerak) kiriting.
3. BotFather bergan **token** ni saqlang (`BOT_TOKEN`). Uni hech kimga bermang va GitHub'ga yuklamang.

## 4. Guruh ID larini olish
Sizga **ikkita alohida yopiq guruh** kerak: *Admin guruh* va *Kuryer guruh*.
1. Telegramda ikkita yangi guruh yarating. Botni ikkalasiga ham **a'zo qilib qo'shing** (kuryer guruhida tugmalar ishlashi uchun bot xabar yuborishi kerak; xohlasangiz admin qiling).
2. Guruh ID sini bilish: guruhga **@RawDataBot** ni qo'shing — u `chat id` ni yozadi (masalan `-1001234567890`). ID ni olgach, @RawDataBot ni guruhdan chiqaring.
3. Admin guruh ID → `ADMIN_GROUP_ID`, kuryer guruh ID → `COURIER_GROUP_ID`.

**Kuryerning Telegram ID si:** kuryer @userinfobot ga `/start` yozadi → u `Id: 123456789` ni ko'rsatadi. Bu raqamni admin panelda kuryer qo'shayotganda **Telegram ID** maydoniga yozadi. Aks holda kuryer guruhdagi «Qabul qilish» tugmasini bosa olmaydi (xavfsizlik uchun).

> Bu guruhlar mijoz sayti yoki mijoz botida ko'rinmaydi.

## 5. Muhit o'zgaruvchilarini sozlash
`.env.example` faylidan nusxa oling:

**CMD:**
```
cd parcel-tracking-bot
copy .env.example backend\.env
copy frontend\.env.example frontend\.env
```
**PowerShell:**
```
cd parcel-tracking-bot
Copy-Item .env.example backend\.env
Copy-Item frontend\.env.example frontend\.env
```
`backend\.env` ni Notepad bilan oching va to'ldiring:

| O'zgaruvchi | Izoh |
|---|---|
| `DATABASE_URL` | PostgreSQL manzili. Sinov uchun SQLite xohlasangiz, `DATABASE_URL` qatorini butunlay o'chirib tashlang |
| `BOT_TOKEN` | BotFather tokeni |
| `ADMIN_GROUP_ID`, `COURIER_GROUP_ID` | 4-bo'limdagi ID lar |
| `SECRET_KEY` | Uzun tasodifiy qator. Yaratish: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `WEBHOOK_SECRET` | Harf/raqam/`_`/`-` dan iborat tasodifiy qator (webhook himoyasi) |
| `FRONTEND_URL` | Lokal: `http://localhost:5173`, Netlify'da: sayt manzili |
| `BACKEND_URL` | Lokal: `http://localhost:8000`, Render'da: backend manzili |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Birinchi administrator (parol kamida 8 belgi, **kuchli** qiling) |
| `BOT_MODE` | Lokal: `polling`, Render: `webhook`, o'chirish: `off` |

## 6. PostgreSQL bazasini yaratish (lokal)
1. https://www.postgresql.org/download/ dan PostgreSQL ni o'rnating (parolni eslab qoling).
2. Baza yarating:
```
psql -U postgres -c "CREATE DATABASE parcel;"
```
3. `backend\.env` da: `DATABASE_URL=postgresql://postgres:PAROLINGIZ@localhost:5432/parcel`

(PostgreSQL o'rnatishni xohlamasangiz, `.env` dagi `DATABASE_URL` qatorini o'chirib tashlang — lokal sinov uchun SQLite fayl yaratiladi. Render'da esa albatta PostgreSQL ishlatiladi.)

## 7. Backend kutubxonalarini o'rnatish
**CMD:**
```
cd backend
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
```
**PowerShell:**
```
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
> PowerShell "skriptlarni bajarish taqiqlangan" desa: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` yozing.

## 8. Backendni lokal ishga tushirish
`backend` papkasida, venv yoqilgan holda:
```
uvicorn app.main:app --reload --port 8000
```
Ishga tushganda avtomatik: migratsiyalar qo'llanadi → birinchi admin yaratiladi → bot ishga tushadi.
- Swagger hujjatlari: http://localhost:8000/docs
- Sog'liq tekshiruvi: http://localhost:8000/health

## 9. Frontendni ishga tushirish
Yangi terminal oching:
```
cd frontend
npm install
npm run dev
```
Sayt: http://localhost:5173

## 10. Birinchi administrator
Alohida buyruq shart emas: backend ishga tushganda `.env` dagi `ADMIN_EMAIL` / `ADMIN_PASSWORD` bilan admin **bir marta** yaratiladi (shu email bazada bo'lmasa). Ochiq ro'yxatdan o'tish yo'q.
Saytda **Kirish** → shu email va parol bilan kiring. Parolni keyin **Sozlamalar** sahifasida almashtirishingiz mumkin.
Kuryerlarni admin panelning **Kuryerlar** sahifasida qo'shasiz — ular shu email/parol bilan kiradi.

## 11. GitHub'ga yuklash
1. https://github.com da yangi **bo'sh** repozitoriy yarating.
2. Loyiha papkasida:
```
git init
git add .
git commit -m "Parcel loyihasi"
git branch -M main
git remote add origin https://github.com/FOYDALANUVCHI/REPO.git
git push -u origin main
```
`.env` fayllari `.gitignore` da — ular yuklanmaydi (shunday bo'lishi kerak).

## 12. Backendni Render'ga joylash
**Variant A (render.yaml bilan, osonroq):**
1. https://render.com → **New → Blueprint** → GitHub repozitoriyingizni tanlang.
2. Render `parcel-api` (web) va `parcel-db` (PostgreSQL) ni yaratadi. `SECRET_KEY` va `WEBHOOK_SECRET` avtomatik yaratiladi.
3. So'ralganda quyidagilarni kiriting: `BOT_TOKEN`, `ADMIN_GROUP_ID`, `COURIER_GROUP_ID`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `FRONTEND_URL`, `BACKEND_URL`.
   - `BACKEND_URL` — Render bergan manzil (masalan `https://parcel-api.onrender.com`). Birinchi deploydan keyin manzilni bilib, **Environment** bo'limida to'g'rilab, qayta deploy qiling.
   - `FRONTEND_URL` — Netlify manzili (13-bo'limdan keyin kiritasiz).

**Variant B (qo'lda):** New → PostgreSQL yarating; New → Web Service → repo → *Root Directory:* `backend`, *Build:* `pip install -r requirements.txt`, *Start:* `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, *Health Check Path:* `/health`. `DATABASE_URL` ga bazaning **Internal Database URL** ini qo'ying. Yuqoridagi o'zgaruvchilarni qo'shing va `BOT_MODE=webhook` qiling.

Migratsiyalar server so'rov qabul qilishdan oldin avtomatik qo'llanadi.

## 13. Frontendni Netlify'ga joylash
1. https://app.netlify.com → **Add new site → Import from Git** → repozitoriyni tanlang.
2. Sozlamalar: *Base directory:* `frontend`, *Build command:* `npm run build`, *Publish directory:* `dist` (`netlify.toml` da ham bor).
3. **Site configuration → Environment variables** ga qo'shing: `VITE_API_URL` = Render backend manzili (oxirida `/` siz).
4. Deploy qiling. Netlify manzilini (masalan `https://parcel.netlify.app`) Render'dagi `FRONTEND_URL` ga yozing (CORS uchun) va backendni qayta deploy qiling.
5. Sahifalarni yangilaganda ishlashi uchun `netlify.toml` va `_redirects` tayyor.

## 14. Webhook'ni sozlash
Alohida buyruq kerak emas. `BOT_MODE=webhook`, `BOT_TOKEN`, `BACKEND_URL` (https) va `WEBHOOK_SECRET` berilgan bo'lsa, backend ishga tushganda webhook'ni **o'zi** o'rnatadi: `BACKEND_URL/api/telegram/webhook`. So'rovlar `X-Telegram-Bot-Api-Secret-Token` sarlavhasi bo'yicha tekshiriladi, noto'g'ri bo'lsa 403 qaytadi.
Webhook va polling bir vaqtda ishlamaydi: polling rejimida webhook o'chiriladi, webhook rejimida polling ishga tushmaydi.
> Render bepul rejasi 15 daqiqa so'rov bo'lmasa uxlab qoladi; birinchi so'rov bir necha soniya kechikadi.

## 15. Tizimni sinash
**Avval testlar (o'z kompyuteringizda):**
```
cd backend
venv\Scripts\activate.bat
pytest -v
```
```
cd frontend
npm install
npm test
npm run build
```
**Qo'lda sinash ketma-ketligi:**
1. Admin sifatida kiring → **Kuryerlar** → kuryer qo'shing (Telegram ID bilan).
2. **Sozlamalar** → «Guruhlarga test xabar yuborish» — ikkala guruhga xabar kelishi kerak.
3. **Buyurtmalar** → yangi buyurtma yarating → admin guruhga xabar keladi.
4. Buyurtma sahifasida kuryerni biriktiring → kuryer guruhida «✅ Qabul qilish / ❌ Rad etish» tugmali xabar keladi.
5. Kuryer (Telegram ID si kiritilgan akkaunt) tugmani bosadi → holat «Kuryer qabul qildi» bo'ladi, admin guruhga xabar boradi.
6. Mijoz botni ochadi → `/start` → «📱 Telefon raqamimni ulash» (buyurtmadagi raqam bilan bir xil) → shundan keyin holat xabarlarini oladi. `/track PZ123456` ham ishlaydi.
7. Kuryer panelida (email/parol bilan) «Yo'lga chiqdim» → «Yetkazib berildi».
8. Saytda `/tracking/PZ...` — barcha tarix ko'rinadi; admin **Statistika** yangilanadi.

> Eslatma: mijozga xabar borishi uchun mijoz botda raqamini ulagan bo'lishi kerak (Telegram boshqa odamga o'zi birinchi yozmaydi).

---

## Xavfsizlik haqida qisqacha
- Parollar bcrypt bilan saqlanadi; JWT token; rollarga qarab ruxsat (admin / kuryer).
- Kuryer faqat o'ziga biriktirilgan buyurtmalarni ko'radi va o'zgartiradi.
- Ochiq tracking sahifasi faqat holat va tarixni ko'rsatadi (telefon va manzil ko'rsatilmaydi).
- Mijoz Telegram'da faqat **o'z** kontaktini ulashi mumkin (boshqa odam raqami qabul qilinmaydi).
- Kuryer guruhidagi tugmalar faqat sozlangan guruhdan va tizimda ro'yxatdan o'tgan kuryerdan qabul qilinadi.
- Maxfiy qiymatlar faqat muhit o'zgaruvchilarida; kodda yo'q.

## Muhit o'zgaruvchilari ro'yxati (checklist)
- [ ] `DATABASE_URL` · [ ] `BOT_TOKEN` · [ ] `ADMIN_GROUP_ID` · [ ] `COURIER_GROUP_ID`
- [ ] `SECRET_KEY` · [ ] `WEBHOOK_SECRET` · [ ] `FRONTEND_URL` · [ ] `BACKEND_URL`
- [ ] `ADMIN_EMAIL` · [ ] `ADMIN_PASSWORD` · [ ] `BOT_MODE` · [ ] Netlify: `VITE_API_URL`

## Ma'lum cheklovlar
- Buyurtmani faqat administrator yaratadi (mijoz saytda buyurtma bera olmaydi — talabda shunday).
- Kuryer Telegram'da rad etganda sabab avtomatik yoziladi («Telegram orqali rad etildi»); batafsil sabab uchun kuryer panelidan foydalaning.
- Foydalanuvchi kirishida urinishlar chegarasi (rate limit) qo'shilmagan; ommaviy ishlatishdan oldin qo'shish tavsiya etiladi.
