# GSR Air Cargo — avia kargo sayti

Xitoydan Toshkentga **katta partiyalar (200 kg dan)** uchun avia kargo sayti. Manzil: **https://avia.gsrlogistics.uz** (boshqa manzil kerak bo'lsa, pastga qarang).

2026-yil 15-dekabrdan sayt faqat katta hajm bilan ishlaydi: bitta partiya 200 kg dan, ulgurji narx. Kichik yuk va shaxsiy posilkalar gsrlogistics.uz da qoladi (avia kargo 0,5 kg dan); eski `/shaxsiy-yuklar/` va `/ru/lichnye-posylki/` sahifalari o'sha yerga yo'naltiriladi.

## Ichida nima bor

- **18 sahifa:** o'zbekcha 8, ruscha 8, inglizcha 1 (`/en/`), xitoycha 1 (`/zh/`).
  - Bosh sahifa, Tijorat yuklari, Narxlar, Taqiqlangan yuklar, Savollar, Aloqa, Ivu → Toshkent, Guanchjou → Toshkent.
  - Xitoycha sahifada Xitoy sotuvchilari uchun Ivu va Guanchjou qabul manzillari (nusxa olish tugmasi bilan).
- **Menejer:** tijorat (katta) yuklar — @DirerctorNFgroup, +998 97 140 55 55.
- **Kalkulyator** (hajmiy vazn, hisob vazni, qo'shimcha xizmatlar; 200 kg dan kichik bo'lsa gsrlogistics.uz ga yo'llaydi) va **Telegram ariza** (menejerga tayyor xabar bilan ochiladi, sayt hech narsa saqlamaydi).
- Faktlar gsrlogistics.uz dan va egasidan: reyslar Pekin, Urumchi, Guanchjoudan; charter mumkin; to'lov 100% yuk kelgandan keyin; sug'urta 0,5% dan; taklif 1 hafta amal qiladi.
- Ulgurji narx hozircha "so'rov bo'yicha": egasi kg narxlarini bersa, `src/config.py` dagi `TIERS` ga yoziladi va sayt hamma joyda (jadval, kalkulyator, JSON-LD, llms.txt) o'zi ko'rsatadi.

### SEO va sun'iy intellekt (AI) uchun

- Har sahifada: `title`, `description`, `canonical`, `hreflang` (uz, ru, en, zh-Hans), Open Graph rasm (1200×630), Twitter card.
- Schema.org JSON-LD: Organization + LocalBusiness (manzil, ish vaqti, xarita, menejer va ofis), Service + Offer (200 kg dan, 5–10 kun; `TIERS` bo'lsa kg narxlari bilan), FAQPage, HowTo, BreadcrumbList; GSR Logistics bosh kompaniya sifatida bog'langan.
- `llms.txt` va `llms-full.txt` — ChatGPT, Claude, Perplexity kabi AI yordamchilar uchun qisqa va to'liq ma'lumot varaqasi.
- `robots.txt` — Google, Yandex, Bing va AI botlarga (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended va boshqalar) ochiq.
- `sitemap.xml` (tillar bog'langan), IndexNow kaliti, favicon va ikonkalar, tez yuklanish (shrift saytning o'zida, rasm yo'q, faqat SVG).

## Saytni joylashtirish (GitHub Pages)

Sayt GitHub Pages orqali ishlaydi: `main` branch, `/docs` papkasi. `docs/CNAME` faylida domen yozilgan.

1. **DNS:** gsrlogistics.uz domeni panelida yozuv qo'shing: turi `CNAME`, nomi `avia`, qiymati `bekzodqodirov.github.io`.
2. **HTTPS:** repo Settings → Pages bo'limida DNS tekshiruvdan o'tgach "Enforce HTTPS" ni yoqing (sertifikat bepul, o'zi chiqadi).
3. **Yangilash:** `src/` da o'zgartirib, `python3 build.py` ni ishga tushiring, keyin `git commit` va `git push`. 1–2 daqiqada sayt yangilanadi.
4. **Tekshiring:** `/`, `/ru/`, `/en/`, `/zh/`, `/robots.txt`, `/sitemap.xml`, `/llms.txt` ochilishi kerak.

GitHub Pages HTTPS ga yo'naltirish, `/sahifa` → `/sahifa/` va `404.html` ni o'zi qiladi. `.htaccess` va `_headers` fayllari Pages'da ishlamaydi, ular faqat boshqa hostingga ko'chsangiz kerak bo'ladi.

**Boshqa manzil kerak bo'lsa** (masalan `gsravia.uz`): `src/config.py` faylida `DOMAIN` ni o'zgartiring va saytni qayta yig'ing (pastga qarang). Canonical, sitemap, JSON-LD, rasmlar va `CNAME` o'zi yangilanadi.

## Ishga tushgandan keyin (birinchi hafta)

1. **Google Search Console:** saytni qo'shing, `https://avia.gsrlogistics.uz/sitemap.xml` ni yuboring. Tasdiqlash uchun DNS TXT yozuvi yoki Google bergan HTML faylni `docs/` ga qo'shing.
2. **Yandex Webmaster:** sayt va sitemap qo'shing (O'zbekistonda Yandex muhim).
3. **Bing Webmaster Tools:** Search Console dan import qiling. ChatGPT qidiruvi va Copilot Bing indeksidan foydalanadi.
4. **IndexNow:** kalit fayli tayyor (`b36837bae0a247b98a7978ea6b923eac.txt`), Bing va Yandex yangi sahifalarni tezroq ko'radi.
5. **Ona saytdan havola:** gsrlogistics.uz/xizmatlar/avia-kargo/ sahifasiga va menyuga avia.gsrlogistics.uz havolasini qo'ying. Ikki sayt bir xil so'zlar uchun bir-biri bilan raqobat qilmasligi uchun ona saytdagi avia sahifa qisqa bo'lsin va batafsil ma'lumot uchun yangi saytga yuborsin.
6. **Xaritalar:** Google Business Profile, Yandex Biznes va 2GIS dagi GSR Logistics kartasiga sayt havolasini qo'shing; mijozlardan sharh so'rang.
7. **Telegram va Instagram:** kanal, Instagram bio va menejer profilida havola.
8. **AI tavsiyalari uchun:** "GSR Air Cargo" nomi va havolasi boshqa saytlarda (kataloglar, xaritalar, sharhlar, yangiliklar) qancha ko'p uchrasa, AI yordamchilar shuncha ko'p tavsiya qiladi. Sayt indeksga kirishi odatda 1–4 hafta oladi.

## Narx, telefon yoki matn o'zgarsa

- Narxlar, telefonlar, manzillar: `src/config.py` (`MIN_KG`, `TIERS`, `TIERS_DATE`, `TG_*`, `TEL_*`).
  - `TIERS` misoli: `[(200, {"o": 8.0, "s": 10.0, "b": 11.0}), (500, {"o": 7.5, "s": 9.5, "b": 10.5})]` — o = oddiy, s = seriyali, b = brend, $/kg.
- Matnlar: `src/text_uz.py`, `src/text_ru.py`, `src/text_en.py`, `src/text_zh.py`.
- Saytni qayta yig'ish (Python 3 kerak; ijtimoiy tarmoq rasmlari uchun Google Chrome):

```
cd src
python3 build.py            # docs/ papkasiga tayyor sayt
python3 build.py --no-og    # rasmlarsiz, tezroq
python3 build.py --preview  # preview/ — veb-serversiz ko'rish uchun
```

## Papkalar

- `docs/` — GitHub Pages beradigan tayyor sayt
- `src/` — manba: matnlar, sozlamalar, generator, CSS va JS

Shrift: Onest (Google Fonts, SIL Open Font License 1.1).
