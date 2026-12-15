"""The 81 provinces keyed by plate code, and a name matcher for messy sources.

Sources spell provinces in many ways ("Eskisehir", "Eskişehir", "ESKİŞEHİR",
"Afyon", "K.Maraş"); ``plate_for`` maps all of them to the plate code, which
is the join key everywhere else in the project.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Province:
    plate: int
    name: str
    nuts1: str


NUTS1_NAMES = {
    "TR1": "İstanbul",
    "TR2": "Batı Marmara",
    "TR3": "Ege",
    "TR4": "Doğu Marmara",
    "TR5": "Batı Anadolu",
    "TR6": "Akdeniz",
    "TR7": "Orta Anadolu",
    "TR8": "Batı Karadeniz",
    "TR9": "Doğu Karadeniz",
    "TRA": "Kuzeydoğu Anadolu",
    "TRB": "Ortadoğu Anadolu",
    "TRC": "Güneydoğu Anadolu",
}

_TABLE = """
1 Adana TR6
2 Adıyaman TRC
3 Afyonkarahisar TR3
4 Ağrı TRA
5 Amasya TR8
6 Ankara TR5
7 Antalya TR6
8 Artvin TR9
9 Aydın TR3
10 Balıkesir TR2
11 Bilecik TR4
12 Bingöl TRB
13 Bitlis TRB
14 Bolu TR4
15 Burdur TR6
16 Bursa TR4
17 Çanakkale TR2
18 Çankırı TR8
19 Çorum TR8
20 Denizli TR3
21 Diyarbakır TRC
22 Edirne TR2
23 Elazığ TRB
24 Erzincan TRA
25 Erzurum TRA
26 Eskişehir TR4
27 Gaziantep TRC
28 Giresun TR9
29 Gümüşhane TR9
30 Hakkari TRB
31 Hatay TR6
32 Isparta TR6
33 Mersin TR6
34 İstanbul TR1
35 İzmir TR3
36 Kars TRA
37 Kastamonu TR8
38 Kayseri TR7
39 Kırklareli TR2
40 Kırşehir TR7
41 Kocaeli TR4
42 Konya TR5
43 Kütahya TR3
44 Malatya TRB
45 Manisa TR3
46 Kahramanmaraş TR6
47 Mardin TRC
48 Muğla TR3
49 Muş TRB
50 Nevşehir TR7
51 Niğde TR7
52 Ordu TR9
53 Rize TR9
54 Sakarya TR4
55 Samsun TR8
56 Siirt TRC
57 Sinop TR8
58 Sivas TR7
59 Tekirdağ TR2
60 Tokat TR8
61 Trabzon TR9
62 Tunceli TRB
63 Şanlıurfa TRC
64 Uşak TR3
65 Van TRB
66 Yozgat TR7
67 Zonguldak TR8
68 Aksaray TR7
69 Bayburt TRA
70 Karaman TR5
71 Kırıkkale TR7
72 Batman TRC
73 Şırnak TRC
74 Bartın TR8
75 Ardahan TRA
76 Iğdır TRA
77 Yalova TR4
78 Karabük TR8
79 Kilis TRC
80 Osmaniye TR6
81 Düzce TR4
"""

PROVINCES: tuple[Province, ...] = tuple(
    Province(int(plate), name, nuts1)
    for plate, name, nuts1 in (line.split() for line in _TABLE.strip().splitlines())
)
BY_PLATE = {province.plate: province for province in PROVINCES}

_ALIASES = {
    "afyon": 3,
    "kmaras": 46,
    "maras": 46,
    "icel": 33,
    "urfa": 63,
    "antep": 27,
    "hakkari": 30,
    "hakkâri": 30,
}

_TURKISH_FOLD = str.maketrans(
    {"ı": "i", "İ": "i", "I": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g"}
    | {"ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c", "â": "a", "î": "i"}
)


def normalize(name: str) -> str:
    """Fold a place name to lowercase ASCII letters only."""
    folded = name.translate(_TURKISH_FOLD)
    folded = unicodedata.normalize("NFKD", folded).encode("ascii", "ignore").decode()
    folded = folded.lower()
    folded = re.sub(r"\b(ili|province|il)\b", "", folded)
    return re.sub(r"[^a-z]", "", folded)


_BY_KEY = {normalize(province.name): province.plate for province in PROVINCES} | {
    normalize(alias): plate for alias, plate in _ALIASES.items()
}


def plate_for(name: str) -> int:
    """Return the plate code for any common spelling of a province name."""
    key = normalize(name)
    if key in _BY_KEY:
        return _BY_KEY[key]
    raise KeyError(f"unknown province name: {name!r}")


def try_plate_for(name: str) -> int | None:
    try:
        return plate_for(name)
    except KeyError:
        return None


_ASCII = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")


def slug(name: str) -> str:
    """URL form of a province name: "Kahramanmaraş" -> "kahramanmaras"."""
    return re.sub(r"[^a-z0-9]+", "-", name.translate(_ASCII).lower()).strip("-")
