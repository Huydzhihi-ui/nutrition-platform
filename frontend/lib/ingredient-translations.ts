/**
 * Vietnamese → English ingredient name mapping.
 *
 * Foods table chỉ có tiếng Anh (USDA + OpenFoodFacts), nhưng user gõ tiếng Việt.
 * Khi user gõ 1 từ tiếng Việt phổ biến, dịch sang tiếng Anh trước khi search.
 *
 * Coverage: ~50 nguyên liệu phổ biến trong ẩm thực Việt.
 */
export const VN_EN_INGREDIENT: Record<string, string> = {
  // Thịt
  "gà": "chicken",
  "ức gà": "chicken breast",
  "đùi gà": "chicken thigh",
  "bò": "beef",
  "thịt bò": "beef",
  "heo": "pork",
  "thịt heo": "pork",
  "lợn": "pork",
  "thịt lợn": "pork",
  "ba chỉ": "pork belly",
  "vịt": "duck",
  "cừu": "lamb",
  "dê": "goat",

  // Hải sản
  "cá": "fish",
  "cá hồi": "salmon",
  "cá ngừ": "tuna",
  "cá basa": "catfish",
  "tôm": "shrimp",
  "tôm sú": "shrimp",
  "mực": "squid",
  "cua": "crab",
  "ghẹ": "crab",

  // Trứng & sữa
  "trứng": "egg",
  "trứng gà": "chicken egg",
  "sữa": "milk",
  "sữa chua": "yogurt",
  "phô mai": "cheese",
  "bơ": "butter",

  // Rau củ
  "cà chua": "tomato",
  "cà rốt": "carrot",
  "khoai tây": "potato",
  "khoai lang": "sweet potato",
  "hành": "onion",
  "hành tây": "onion",
  "hành lá": "scallion",
  "tỏi": "garlic",
  "gừng": "ginger",
  "sả": "lemongrass",
  "ớt": "chili",
  "rau bina": "spinach",
  "rau cải": "cabbage",
  "rau muống": "water spinach",
  "bông cải": "broccoli",
  "súp lơ": "cauliflower",
  "đậu hà lan": "pea",
  "đậu phụ": "tofu",
  "đậu hũ": "tofu",
  "nấm": "mushroom",
  "bắp": "corn",
  "ngô": "corn",
  "bí đỏ": "pumpkin",
  "bí xanh": "zucchini",
  "dưa leo": "cucumber",

  // Tinh bột
  "cơm": "rice cooked",
  "gạo": "rice",
  "bún": "rice noodle",
  "phở": "rice noodle",
  "mì": "noodle",
  "miến": "glass noodle",
  "bánh mì": "bread",

  // Trái cây
  "chuối": "banana",
  "táo": "apple",
  "cam": "orange",
  "xoài": "mango",
  "dứa": "pineapple",
  "thơm": "pineapple",
  "đu đủ": "papaya",
  "dưa hấu": "watermelon",
  "nho": "grape",

  // Gia vị (thường ít cal nên không quan trọng macros)
  "muối": "salt",
  "đường": "sugar",
  "tiêu": "pepper",
  "nước mắm": "fish sauce",
  "tương": "soy sauce",
  "dầu ăn": "vegetable oil",
  "dầu dừa": "coconut oil",
  "dầu olive": "olive oil",
}

/**
 * Translate a Vietnamese ingredient name to English for searching foods table.
 * Fall back to the original term if no translation exists.
 *
 * Strategy: lowercase, strip diacritics-aware exact match, then partial.
 */
export function translateIngredient(input: string): string {
  if (!input) return input
  const lower = input.trim().toLowerCase()

  // Exact match first
  if (VN_EN_INGREDIENT[lower]) return VN_EN_INGREDIENT[lower]

  // Multi-word: try matching the whole phrase, then fall back to first word
  const words = lower.split(/\s+/)
  for (let n = words.length; n >= 1; n--) {
    const phrase = words.slice(0, n).join(" ")
    if (VN_EN_INGREDIENT[phrase]) return VN_EN_INGREDIENT[phrase]
  }

  // Try last word too (e.g. "gà rán" → "gà" → "chicken")
  if (VN_EN_INGREDIENT[words[0]]) return VN_EN_INGREDIENT[words[0]]

  // No translation — return as-is (still searches DB, may match brand names)
  return input
}
