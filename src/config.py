"""Single source of truth for the GSR Air Cargo site.

Change DOMAIN here and run build.py again if the site moves to another address.
All facts below come from gsrlogistics.uz and from the owner.
2026-12-15: the owner turned this site into bulk air cargo only: batches from 200 kg.
Small parcels and personal orders stay on gsrlogistics.uz (its air cargo page takes 0.5 kg and up).
"""

DOMAIN = "https://avia.gsrlogistics.uz"   # no trailing slash
PARENT = "https://gsrlogistics.uz"
# GSR FTL: full trucks and full containers from China (sister site, live since 2026-12-25)
FTL = "https://ftl.gsrlogistics.uz"
FTL_P = {"uz": "/", "ru": "/ru/", "en": "/en/", "zh": "/zh/"}
PARENT_ORG_ID = "https://gsrlogistics.uz/#organization"
BUILD_DATE = "2026-12-15"

# Bulk air cargo (owner, 2026-12-15): one batch from MIN_KG.
MIN_KG = 200
VOL_DIV = 5000          # volume weight = L x W x H (cm) / 5000, as on gsrlogistics.uz

# Wholesale USD-per-kg rates for batches from MIN_KG, by goods category
# (o = ordinary, s = serial/commercial, b = branded). Only the owner sets these.
# Format: [(from_kg, {"o": rate, "s": rate, "b": rate}), ...] sorted by from_kg; the first from_kg must be MIN_KG.
# Empty list = the site says "price on request" and the calculator shows chargeable weight only.
TIERS = []
TIERS_DATE = None       # "YYYY-MM-DD" when TIERS were confirmed by the owner

# Retail air cargo on the parent site (small parcels go there): gsrlogistics.uz /xizmatlar/avia-kargo/, checked 2026-12-15
RETAIL_MIN_KG = 0.5
RETAIL_FROM = 9         # USD/kg, ordinary goods
# Road cargo on the parent site (gsrlogistics.uz /narxlar/, updated 2026-12-10): from 130 USD/m3, minimum 1 m3, 15-25 days
ROAD_FROM = 130

# Manager for bulk (commercial) air cargo (from the owner, 2026-12-09; Telegram handle checked on t.me).
# The personal-cargo manager (@Abduvakhabovvv) left the site on 2026-12-15 with the small-parcel pages.
TG_COMMERCIAL = "DirerctorNFgroup"
TEL_COMMERCIAL = "+998971405555"
TEL_COMMERCIAL_H = "+998 97 140 55 55"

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
    "prices":     {"uz": "narxlar/",             "ru": "ru/ceny/",                  "en": None, "zh": None},
    "forbidden":  {"uz": "taqiqlangan-yuklar/",  "ru": "ru/zapreshchennye-gruzy/",  "en": None, "zh": None},
    "faq":        {"uz": "savollar/",            "ru": "ru/voprosy/",               "en": None, "zh": None},
    "contacts":   {"uz": "aloqa/",               "ru": "ru/kontakty/",              "en": None, "zh": None},
    "yiwu":       {"uz": "ivu-toshkent/",        "ru": "ru/iu-tashkent/",           "en": None, "zh": None},
    "guangzhou":  {"uz": "guanchjou-toshkent/",  "ru": "ru/guanchzhou-tashkent/",   "en": None, "zh": None},
}

# Retired pages -> where they now point (small parcels live on the parent site). Built as redirect stubs.
REDIRECTS = {
    "shaxsiy-yuklar/":    ("uz", PARENT + P["avia"]["uz"]),
    "ru/lichnye-posylki/": ("ru", PARENT + P["avia"]["ru"]),
}
