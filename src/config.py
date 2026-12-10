"""Single source of truth for the GSR Air Cargo site.

Change DOMAIN here and run build.py again if the site moves to another address.
All facts below come from gsrlogistics.uz (prices dated 2026-09-08) and from the owner (manager contacts, 2026-12-09).
"""

DOMAIN = "https://avia.gsrlogistics.uz"   # no trailing slash
PARENT = "https://gsrlogistics.uz"
PARENT_ORG_ID = "https://gsrlogistics.uz/#organization"
BUILD_DATE = "2026-12-09"
PRICES_DATE = "2026-09-08"

# Air tariffs, USD per kg (gsrlogistics.uz /xizmatlar/avia-kargo/)
RATES = {"o": 9.0, "s": 11.5, "b": 12.0}
MIN_KG = 0.5
VOL_DIV = 5000

# Managers (from the owner, 2026-12-09; both Telegram handles checked on t.me)
TG_COMMERCIAL = "DirerctorNFgroup"
TEL_COMMERCIAL = "+998971405555"
TEL_COMMERCIAL_H = "+998 97 140 55 55"
TG_PERSONAL = "Abduvakhabovvv"
TEL_PERSONAL = "+998993976106"
TEL_PERSONAL_H = "+998 99 397 61 06"

# Company / office (gsrlogistics.uz /aloqa/)
TEL_OFFICE = "+998950183333"
TEL_OFFICE_H = "+998 95 018 33 33"
EMAIL = "b.e.kodirov@gmail.com"
TG_BOT = "GSR_GROUP_AGENT_bot"
TG_CHANNEL = "gsrlogistics"
INSTAGRAM = "gsrgroup.uz"
FACEBOOK = "gsrlogistics"
YANDEX_MAP = "https://yandex.uz/maps/org/98882247475/"
GEO = (41.3208, 69.2531)
POSTCODE = "100011"

# China receiving points (published on gsrlogistics.uz /aloqa/)
YIWU_ADDR = "浙江省义乌市稠江街道荷花南街2255号"
YIWU_RECV = "周先生（小周）"
YIWU_TEL = "+86 134 2908 9596"
GZ_ADDR = "广州市白云区钟落潭镇小罗永宁路89号 嘉宇物流有限公司"
GZ_TEL = "+86 185 8851 5113, +86 186 2077 6057"

# Parent site pages (checked live on gsrlogistics.uz, 2026-12-09)
P = {
    "avto":     {"uz": "/xizmatlar/avto-kargo/", "ru": "/ru/uslugi/avto-kargo/", "en": "/en/services/truck-cargo/"},
    "avia":     {"uz": "/xizmatlar/avia-kargo/", "ru": "/ru/uslugi/avia-kargo/", "en": "/en/services/air-cargo/"},
    "rail":     {"uz": "/xizmatlar/temir-yol-konteyner/", "ru": "/ru/uslugi/zhd-konteyner/", "en": "/en/services/rail-container/"},
    "buy":      {"uz": "/xizmatlar/sotib-olish/", "ru": "/ru/uslugi/vykup-tovarov/", "en": "/en/services/buying-agent/"},
    "sourcing": {"uz": "/xizmatlar/tovar-topish/", "ru": "/ru/uslugi/poisk-tovarov/", "en": "/en/services/sourcing/"},
    "customs":  {"uz": "/xizmatlar/bojxona/", "ru": "/ru/uslugi/tamozhnya/", "en": "/en/services/customs/"},
    "tracking": {"uz": "/kuzatuv/", "ru": "/ru/otslezhivanie/", "en": "/en/tracking/"},
    "services": {"uz": "/xizmatlar/", "ru": "/ru/uslugi/", "en": "/en/services/"},
    "home":     {"uz": "/", "ru": "/ru/", "en": "/en/"},
}

LANGS = ["uz", "ru", "en", "zh"]

# page key -> slug per language (None = page not in that language)
PAGES = {
    "home":       {"uz": "",                     "ru": "ru/",                       "en": "en/", "zh": "zh/"},
    "commercial": {"uz": "tijorat-yuklari/",     "ru": "ru/kommercheskie-gruzy/",   "en": None, "zh": None},
    "personal":   {"uz": "shaxsiy-yuklar/",      "ru": "ru/lichnye-posylki/",       "en": None, "zh": None},
    "prices":     {"uz": "narxlar/",             "ru": "ru/ceny/",                  "en": None, "zh": None},
    "forbidden":  {"uz": "taqiqlangan-yuklar/",  "ru": "ru/zapreshchennye-gruzy/",  "en": None, "zh": None},
    "faq":        {"uz": "savollar/",            "ru": "ru/voprosy/",               "en": None, "zh": None},
    "contacts":   {"uz": "aloqa/",               "ru": "ru/kontakty/",              "en": None, "zh": None},
    "yiwu":       {"uz": "ivu-toshkent/",        "ru": "ru/iu-tashkent/",           "en": None, "zh": None},
    "guangzhou":  {"uz": "guanchjou-toshkent/",  "ru": "ru/guanchzhou-tashkent/",   "en": None, "zh": None},
}
