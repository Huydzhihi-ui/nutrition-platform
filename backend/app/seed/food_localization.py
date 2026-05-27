"""Vietnamese food dataset normalization helpers.

This module is intentionally deterministic and offline. It does not try to be
a full machine translator; it normalizes common USDA/OpenFoodFacts names into a
Vietnamese display name and keeps the English source name for search fallback.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any


TYPE_VI: dict[str, str] = {
    "Beverages": "Đồ uống",
    "Dairy": "Sữa và chế phẩm",
    "Fruits": "Trái cây",
    "Grains": "Ngũ cốc",
    "Meat & Poultry": "Thịt và gia cầm",
    "Other": "Khác",
    "Seafood": "Cá và hải sản",
    "Snacks & Sweets": "Đồ ăn vặt và đồ ngọt",
    "Vegetables": "Rau củ",
    "Branded/Packaged": "Thực phẩm đóng gói",
}


CATEGORY_RULES: list[tuple[str, str]] = [
    ("fruit", "Trái cây"),
    ("vegetable", "Rau củ"),
    ("juice", "Nước ép"),
    ("beverage", "Đồ uống"),
    ("water", "Nước uống"),
    ("milk", "Sữa"),
    ("cheese", "Phô mai"),
    ("yogurt", "Sữa chua"),
    ("egg", "Trứng"),
    ("poultry", "Gia cầm"),
    ("chicken", "Thịt gà"),
    ("beef", "Thịt bò"),
    ("pork", "Thịt heo"),
    ("lamb", "Thịt cừu"),
    ("fish", "Cá"),
    ("shellfish", "Hải sản có vỏ"),
    ("seafood", "Cá và hải sản"),
    ("bread", "Bánh mì"),
    ("cereal", "Ngũ cốc ăn sáng"),
    ("pasta", "Mì nui"),
    ("rice", "Gạo và cơm"),
    ("grain", "Ngũ cốc"),
    ("snack", "Đồ ăn vặt"),
    ("candy", "Kẹo"),
    ("chocolate", "Sô cô la"),
    ("cake", "Bánh ngọt"),
    ("cookie", "Bánh quy"),
    ("sauce", "Nước sốt"),
    ("oil", "Dầu ăn"),
    ("baby", "Thực phẩm trẻ em"),
    ("legume", "Đậu và hạt họ đậu"),
]


PHRASE_TRANSLATIONS: list[tuple[str, str]] = [
    ("beer can chicken rub", "gia vị ướp gà nướng kiểu beer-can chicken"),
    ("root beer", "nước ngọt root beer"),
    ("potato chips", "khoai tây chiên"),
    ("microwave popcorn", "bắp rang lò vi sóng"),
    ("ready rice", "cơm ăn liền"),
    ("sandwich creme cookies", "bánh quy kẹp kem"),
    ("ground beef patties", "chả bò xay"),
    ("ground beef patty", "chả bò xay"),
    ("beef patties", "chả bò"),
    ("beef patty", "chả bò"),
    ("chicken nuggets", "nugget gà"),
    ("chicken bites", "miếng gà"),
    ("boneless chicken bites", "miếng gà không xương"),
    ("chicken sausage", "xúc xích gà"),
    ("roast beef", "bò nướng lát"),
    ("rib eye steak", "bít tết ribeye"),
    ("ribeye steak", "bít tết ribeye"),
    ("beef franks", "xúc xích bò"),
    ("orange juice drink", "nước cam"),
    ("chicken breast", "ức gà"),
    ("chicken thigh", "đùi gà"),
    ("chicken wing", "cánh gà"),
    ("ground beef", "thịt bò xay"),
    ("beef steak", "bít tết bò"),
    ("pork chop", "sườn heo"),
    ("pork loin", "thăn heo"),
    ("salmon fillet", "phi lê cá hồi"),
    ("tuna", "cá ngừ"),
    ("white rice", "cơm trắng"),
    ("brown rice", "gạo lứt"),
    ("orange juice", "nước cam"),
    ("apple juice", "nước ép táo"),
    ("soy milk", "sữa đậu nành"),
    ("whole milk", "sữa nguyên kem"),
    ("skim milk", "sữa tách béo"),
    ("greek yogurt", "sữa chua Hy Lạp"),
    ("peanut butter", "bơ đậu phộng"),
    ("olive oil", "dầu ô liu"),
    ("sunflower oil", "dầu hướng dương"),
    ("coconut oil", "dầu dừa"),
    ("wheat bread", "bánh mì lúa mì"),
    ("white bread", "bánh mì trắng"),
    ("barbecue sauce", "sốt BBQ"),
    ("bbq sauce", "sốt BBQ"),
    ("fruit juice cocktail", "cocktail nước ép trái cây"),
    ("sparkling fruit juice", "nước ép trái cây có gas"),
    ("cold pressed juice", "nước ép lạnh"),
    ("olive oil", "dầu ô liu"),
]


WORD_TRANSLATIONS: list[tuple[str, str]] = [
    ("raw", "sống"),
    ("fresh", "tươi"),
    ("frozen", "đông lạnh"),
    ("cooked", "đã nấu"),
    ("boiled", "luộc"),
    ("fried", "chiên"),
    ("grilled", "nướng"),
    ("roasted", "rang/nướng"),
    ("baked", "nướng"),
    ("smoked", "xông khói"),
    ("dried", "sấy khô"),
    ("canned", "đóng hộp"),
    ("prepared", "chế biến sẵn"),
    ("unsalted", "không muối"),
    ("salted", "có muối"),
    ("sweetened", "có đường"),
    ("unsweetened", "không đường"),
    ("lowfat", "ít béo"),
    ("low-fat", "ít béo"),
    ("nonfat", "không béo"),
    ("whole", "nguyên hạt"),
    ("lean", "nạc"),
    ("ground", "xay"),
    ("breast", "ức"),
    ("thigh", "đùi"),
    ("wing", "cánh"),
    ("beef", "thịt bò"),
    ("pork", "thịt heo"),
    ("chicken", "thịt gà"),
    ("turkey", "gà tây"),
    ("lamb", "thịt cừu"),
    ("fish", "cá"),
    ("salmon", "cá hồi"),
    ("shrimp", "tôm"),
    ("crab", "cua"),
    ("egg", "trứng"),
    ("milk", "sữa"),
    ("cheese", "phô mai"),
    ("yogurt", "sữa chua"),
    ("butter", "bơ"),
    ("cream", "kem"),
    ("rice", "gạo/cơm"),
    ("bread", "bánh mì"),
    ("noodle", "mì"),
    ("pasta", "mì nui"),
    ("oat", "yến mạch"),
    ("corn", "bắp"),
    ("wheat", "lúa mì"),
    ("bean", "đậu"),
    ("peanut", "đậu phộng"),
    ("almond", "hạnh nhân"),
    ("cashew", "hạt điều"),
    ("apple", "táo"),
    ("banana", "chuối"),
    ("orange", "cam"),
    ("grape", "nho"),
    ("mango", "xoài"),
    ("pineapple", "dứa"),
    ("watermelon", "dưa hấu"),
    ("strawberry", "dâu tây"),
    ("avocado", "bơ"),
    ("tomato", "cà chua"),
    ("potato", "khoai tây"),
    ("sweet potato", "khoai lang"),
    ("carrot", "cà rốt"),
    ("broccoli", "bông cải xanh"),
    ("spinach", "rau bina"),
    ("lettuce", "xà lách"),
    ("cabbage", "bắp cải"),
    ("onion", "hành tây"),
    ("garlic", "tỏi"),
    ("juice", "nước ép"),
    ("water", "nước"),
    ("coffee", "cà phê"),
    ("tea", "trà"),
    ("soup", "súp"),
    ("sauce", "nước sốt"),
    ("oil", "dầu"),
    ("candy", "kẹo"),
    ("cookie", "bánh quy"),
    ("cake", "bánh ngọt"),
    ("chocolate", "sô cô la"),
    ("beer", "bia"),
    ("alcoholic", "có cồn"),
    ("regular", "thường"),
    ("light", "nhẹ"),
    ("carb", "carb"),
    ("pulp", "tép"),
    ("fortified", "bổ sung vi chất"),
    ("concentrate", "cô đặc"),
    ("refrigerated", "bảo quản lạnh"),
    ("chilled", "ướp lạnh"),
    ("diluted", "pha loãng"),
    ("undiluted", "chưa pha loãng"),
    ("calcium", "canxi"),
    ("vitamin", "vitamin"),
    ("plain", "nguyên vị"),
    ("barbecue", "BBQ"),
    ("bbq", "BBQ"),
    ("flavour", "vị"),
    ("flavor", "vị"),
    ("cheese-flavor", "vị phô mai"),
    ("barbecue-flavor", "vị BBQ"),
    ("salt", "muối"),
    ("reduced", "giảm"),
    ("fat-free", "không béo"),
    ("free", "không"),
    ("nuggets", "nugget"),
    ("patties", "miếng chả"),
    ("patty", "miếng chả"),
    ("bites", "miếng"),
    ("rub", "gia vị ướp"),
    ("seasoning", "gia vị"),
    ("mix", "hỗn hợp"),
    ("seltzer", "nước seltzer"),
    ("margarita", "margarita"),
    ("popcorn", "bắp rang"),
    ("chips", "chiên"),
    ("drink", "đồ uống"),
]


_TOKEN_RE = re.compile(r"\b[a-z][a-z-]*\b")
_VI_MARKS = "ăâđêôơưáàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ"
_NOISE_PREFIXES = (
    "alcoholic beverage",
    "alcoholic beverages",
    "beverages",
    "beverage",
    "snacks",
    "snack",
    "cereals ready-to-eat",
    "cereals",
    "cereal",
    "tomato products",
)

_DROP_PHRASES = (
    "includes foods for usda's food distribution program",
    "for usda school commodity program",
    "usda school commodity program",
    "all natural",
    "100% all natural",
    "fully cooked",
)


def strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").replace("đ", "d").replace("Đ", "D")


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return None
    return re.sub(r"\s+", " ", text)


def _title_vi(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" ,.-")
    return text[:1].upper() + text[1:] if text else text


def _dedupe_csv_parts(text: str) -> str:
    parts = [p.strip() for p in text.split(",") if p.strip()]
    out: list[str] = []
    seen: set[str] = set()
    for part in parts:
        key = re.sub(r"[^a-z0-9ăâđêôơưáàảãạắằẳẵặấầẩẫậéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]+", " ", part.lower()).strip()
        if key and key not in seen:
            out.append(part)
            seen.add(key)
    return ", ".join(out)


def _normalize_english_source(name: str) -> str:
    text = name.lower()
    text = re.sub(r"[\"'“”‘’]+", " ", text)
    text = text.replace("&", " and ")
    text = re.sub(r"[_/]+", " ", text)
    text = re.sub(r"\([^)]*(usda|distribution program|commodity program)[^)]*\)", " ", text)
    text = re.sub(r"\b#?\d+(\.\d+)?\s*(fl\s*)?(oz|ounce|ounces|g|gram|grams|kg|ml|l|lb|lbs|count|ct)\b", " ", text)
    text = re.sub(r"\b\d+\s*/\s*\d+(\.\d+)?\s*(oz|g|ml|l)\b", " ", text)
    text = re.sub(r"\b\d+(\.\d+)?\s*%\s*", "", text)
    text = re.sub(r"\b\d+\s*(count|ct)\b", " ", text)
    text = re.sub(r"#\d+\s*can", " ", text)
    for phrase in _DROP_PHRASES:
        text = text.replace(phrase, " ")
    for prefix in _NOISE_PREFIXES:
        text = re.sub(rf"^\s*{re.escape(prefix)}\s*,?\s*", "", text)
    text = re.sub(r"\s+", " ", text).strip(" ,.-")
    return _dedupe_csv_parts(text)


def _contains_any(text: str, *needles: str) -> bool:
    return any(needle in text for needle in needles)


def _clean_modifier_tail(text: str) -> list[str]:
    modifiers: list[str] = []
    checks = [
        ("low carb", "ít carb"),
        ("higher alcohol", "độ cồn cao"),
        ("non-alcoholic", "không cồn"),
        ("light", "nhẹ"),
        ("regular", "thường"),
        ("no pulp", "không tép"),
        ("with pulp", "có tép"),
        ("unsweetened", "không đường"),
        ("sweetened", "có đường"),
        ("reduced fat", "giảm béo"),
        ("fat free", "không béo"),
        ("fat-free", "không béo"),
        ("lightly salted", "ít muối"),
        ("without salt", "không muối"),
        ("unsalted", "không muối"),
        ("salted", "có muối"),
        ("barbecue", "vị BBQ"),
        ("barbeque", "vị BBQ"),
        ("bbq", "vị BBQ"),
        ("sour cream and onion", "vị kem chua hành"),
        ("cheese", "vị phô mai"),
        ("butter", "vị bơ"),
        ("strawberry", "vị dâu"),
        ("orange", "vị cam"),
        ("watermelon", "vị dưa hấu"),
    ]
    for needle, label in checks:
        if needle in text and label not in modifiers:
            modifiers.append(label)
    return modifiers


def _brand_hint(text: str) -> str | None:
    brands = [
        "bud light", "budweiser select", "budweiser", "quaker", "breyers",
        "ocean spray", "mcdonald's", "oscar mayer", "arizona", "act ii",
        "angus", "armour", "7-eleven", "7 select",
    ]
    for brand in brands:
        if brand in text:
            return brand.title().replace("Mcdonald'S", "McDonald's").replace("Act Ii", "ACT II")
    return None


def _semantic_food_name(original: str, category: Any = None, food_type: Any = None) -> str | None:
    text = _normalize_english_source(original)
    compact = f" {text} "
    brand = _brand_hint(text)
    mods = _clean_modifier_tail(text)
    raw_lower = original.lower()
    has_beer = bool(re.search(r"\bbeer\b", text))

    if "beer can chicken rub" in text:
        return "Gia vị ướp gà nướng kiểu beer-can chicken"
    if has_beer and "chicken rub" in text:
        return "Gia vị ướp gà nướng kiểu beer-can chicken"
    if has_beer and "seasoning rub" in text:
        return "Gia vị ướp kiểu Thái vị bia" if "thai" in text else "Gia vị ướp vị bia"
    if has_beer and ("bratwurst" in text or "brats" in text):
        return "Xúc xích bratwurst vị bia"
    if has_beer and "cracker" in text:
        if "cheddar" in text:
            return "Bánh cracker phô mai cheddar vị bia"
        return "Bánh cracker vị bia"
    if has_beer and "chocolate" in text:
        return "Sô cô la vị bia"
    if has_beer and "bread mix" in text:
        if "roasted garlic" in text:
            return "Bột trộn bánh mì vị bia và tỏi nướng"
        if "rosemary" in text:
            return "Bột trộn bánh mì vị bia và hương thảo"
        return "Bột trộn bánh mì vị bia"
    if has_beer and "battered shrimp" in text:
        return "Tôm tẩm bột bia"
    if has_beer and "kraut" in text:
        return "Dưa cải muối vị bia thủ công" if "craft" in text else "Dưa cải muối vị bia"
    if "beer battered" in text and "pollock" in text:
        return "Cá pollock tẩm bột bia"
    if "beer battered" in text and "onion rings" in text:
        return "Hành vòng tẩm bột bia"
    if "beer battered" in text:
        return "Món tẩm bột bia"
    if "root beer" in text or "rootbeer" in text:
        return "Nước ngọt root beer"
    if "birch beer" in text:
        return "Nước ngọt birch beer"
    if "ginger beer" in text:
        return "Nước gừng có gas"
    if "beerwurst" in text:
        if "pork and beef" in text:
            return "Xúc xích beerwurst heo và bò"
        if "pork" in text:
            return "Xúc xích beerwurst heo"
        return "Xúc xích beerwurst"
    if has_beer and ("alcoholic beverage" in raw_lower or "alcoholic beverages" in raw_lower or "malt beer" in text or text.startswith("beer")):
        if brand and "bud" in brand.lower():
            return f"Bia {brand}"
        suffix = f" {' '.join(mods)}" if mods else ""
        return _title_vi(f"Bia{suffix}")

    if "orange juice" in text:
        labels = [m for m in mods if m not in ("vị cam",)]
        if "from concentrate" in text:
            labels.append("từ nước cô đặc")
        if "with added calcium" in text:
            labels.append("bổ sung canxi")
        return _title_vi("Nước cam" + (f" ({', '.join(dict.fromkeys(labels))})" if labels else ""))
    if "apple juice" in text:
        return "Nước ép táo"
    if "fruit juice cocktail" in text:
        if "watermelon" in text:
            return "Cocktail nước ép trái cây vị dưa hấu"
        return "Cocktail nước ép trái cây"
    if "sparkling fruit juice" in text:
        return "Nước ép trái cây có gas"
    if "seltzer" in text:
        flavor = " vị dâu margarita" if "strawberry" in text and "margarita" in text else ""
        return _title_vi(f"Nước seltzer{flavor}")

    if "potato chips" in text:
        labels = [m for m in mods if m.startswith("vị") or m in ("ít muối", "không muối", "giảm béo", "không béo", "có muối")]
        return _title_vi("Khoai tây chiên" + (f" {', '.join(dict.fromkeys(labels))}" if labels else ""))
    if "banana chips" in text:
        return _title_vi("Chuối sấy giòn" + (" ít muối" if "lightly salted" in text else ""))
    if "pita chips" in text:
        labels = []
        if "garlic" in text:
            labels.append("tỏi")
        if "parmesan" in text:
            labels.append("parmesan")
        return _title_vi("Bánh pita giòn" + (f" vị {' và '.join(labels)}" if labels else ""))
    if "popcorn" in text:
        return _title_vi("Bắp rang bơ lò vi sóng" if "microwave" in text and "butter" in text else "Bắp rang")

    if "chicken breast" in text and _contains_any(text, "nugget", "nuggets"):
        return "Nugget ức gà"
    if "chicken nuggets" in text:
        return "Nugget gà"
    if "chicken breast" in text and "99" in original and "fat free" in text:
        return "Ức gà ít béo"
    if "boneless chicken bites" in text or ("chicken bites" in text and "boneless" in text):
        return _title_vi("Miếng gà không xương" + (" vị BBQ" if _contains_any(text, "bbq", "barbecue") else ""))
    if "chicken sausage" in text and "pizza" in text:
        return "Pizza xúc xích gà vị BBQ"
    if "chicken sausage" in text:
        return "Xúc xích gà"
    if "chicken breast" in text:
        labels = []
        if "skinless" in text:
            labels.append("bỏ da")
        if "boneless" in text:
            labels.append("không xương")
        if "cooked" in text:
            labels.append("đã nấu")
        if "grilled" in text:
            labels.append("nướng")
        return _title_vi("Ức gà" + (f" ({', '.join(labels)})" if labels else ""))

    if "ground beef" in text and _contains_any(text, "patties", "patty"):
        labels = []
        if "grass fed" in text:
            labels.append("bò ăn cỏ")
        if "organic" in text:
            labels.append("hữu cơ")
        return _title_vi("Chả bò xay" + (f" ({', '.join(labels)})" if labels else ""))
    if "beef pattie" in text or "beef patty" in text or "beef patties" in text:
        return _title_vi("Chả bò" + (" vị BBQ" if _contains_any(text, "bbq", "barbecue") else ""))
    if "roast beef" in text:
        return "Bò nướng lát"
    if "rib eye steak" in text or "ribeye steak" in text:
        labels = []
        if "boneless" in text:
            labels.append("không xương")
        if "grilled" in text or "cooked" in text:
            labels.append("nướng")
        return _title_vi("Bít tết ribeye bò" + (f" ({', '.join(labels)})" if labels else ""))
    if "beef franks" in text:
        return "Xúc xích bò"
    if "ham" in text and "pork" in text:
        return "Thịt nguội heo"

    if "ready rice" in text:
        if "basmati" in text:
            return "Cơm basmati ăn liền"
        return "Cơm ăn liền"
    if "arroz con pollo" in text:
        return "Gói gia vị cơm gà Arroz con Pollo"

    if "sandwich creme cookies" in text:
        return "Bánh quy kẹp kem thập cẩm"
    if "peanut butter" in text and "cookie" in text:
        return "Bánh quy bơ đậu phộng"
    if "assorted chocolates" in text:
        return "Sô cô la thập cẩm"
    if "ice cream" in text or "ice creams" in text:
        labels = []
        if "chocolate" in text:
            labels.append("sô cô la")
        if "vanilla" in text:
            labels.append("vanilla")
        if "strawberry" in text:
            labels.append("dâu")
        if "mint" in text:
            labels.append("bạc hà")
        return _title_vi("Kem" + (f" vị {', '.join(dict.fromkeys(labels))}" if labels else ""))

    return None


def normalize_food_type(value: Any) -> str | None:
    text = _clean_text(value)
    if text is None:
        return None
    return TYPE_VI.get(text, text)


def normalize_food_category(value: Any, fallback_type: Any = None) -> str | None:
    text = _clean_text(value)
    if text:
        lowered = text.lower()
        for needle, vi in CATEGORY_RULES:
            if needle in lowered:
                return vi
        if lowered.startswith("en:"):
            parts = [p.replace("en:", "").replace("-", " ") for p in lowered.split(",")]
            return parts[0].strip().title() if parts else normalize_food_type(fallback_type)
        return text
    return normalize_food_type(fallback_type)


def localize_food_name(name: Any, category: Any = None, food_type: Any = None) -> str:
    original = _clean_text(name) or "Không rõ tên"
    semantic = _semantic_food_name(original, category, food_type)
    if semantic:
        return semantic

    text = _normalize_english_source(original)
    text = re.sub(r"\s+", " ", text).strip()

    for phrase, vi in PHRASE_TRANSLATIONS:
        text = re.sub(rf"\b{re.escape(phrase)}\b", vi, text)

    word_map = dict(WORD_TRANSLATIONS)

    def replace_token(match: re.Match[str]) -> str:
        token = match.group(0)
        return word_map.get(token, token)

    text = _TOKEN_RE.sub(replace_token, text)
    text = re.sub(r"\s*,\s*", ", ", text)
    text = re.sub(r"\bwith\b", "với", text, flags=re.IGNORECASE)
    text = re.sub(r"\band\b", "và", text, flags=re.IGNORECASE)
    text = re.sub(r"\bwithout\b", "không", text, flags=re.IGNORECASE)
    text = re.sub(r"\bin\b", "trong", text, flags=re.IGNORECASE)
    text = re.sub(r"\bfrom\b", "từ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bmade từ\b", "làm từ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip(" ,")
    text = _dedupe_csv_parts(text)

    if text == original.lower() or not any(ch in _VI_MARKS for ch in text):
        cat_vi = normalize_food_category(category, food_type)
        if cat_vi and cat_vi != "Khác":
            return f"{cat_vi} - {original}"
        return original

    return _title_vi(text)


def build_search_aliases(*values: Any) -> str | None:
    aliases: list[str] = []
    seen: set[str] = set()

    def add(alias: str) -> None:
        alias = re.sub(r"\s+", " ", alias).strip(" |,.-")
        key = alias.lower()
        if key and key not in seen:
            aliases.append(alias)
            seen.add(key)

    for value in values:
        text = _clean_text(value)
        if text is None:
            continue
        candidates = [text, strip_accents(text)]
        normalized = _normalize_english_source(text)
        if normalized and normalized != text:
            candidates.extend([normalized, strip_accents(normalized)])
        for candidate in list(candidates):
            no_flavor_word = re.sub(r"\b(vị|vi)\b", " ", candidate, flags=re.IGNORECASE)
            if no_flavor_word != candidate:
                candidates.append(no_flavor_word)
        for alias in candidates:
            add(alias)
    return " | ".join(aliases) if aliases else None
