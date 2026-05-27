// Controlled scope: ordinary adult diet under Vietnam MOH / NIN 2016 macro ranges.
// Separate standards are required for children, pregnancy/lactation, disease diets
// and user-configured performance plans.
export const VN_RNI_2016_ADULT_MACRO_ENERGY_RANGES = {
  protein: [0.13, 0.20],
  carbs: [0.55, 0.65],
  fat: [0.20, 0.25],
} as const

export const ENERGY_KCAL_PER_GRAM = {
  protein: 4,
  carbs: 4,
  fat: 9,
} as const

export type MacroKey = keyof typeof VN_RNI_2016_ADULT_MACRO_ENERGY_RANGES
export type MacroGramRange = { min: number; max: number }

export function adultMacroGramRanges(targetCal: number): Record<MacroKey, MacroGramRange> {
  return (Object.keys(VN_RNI_2016_ADULT_MACRO_ENERGY_RANGES) as MacroKey[]).reduce((ranges, macro) => {
    const [minPct, maxPct] = VN_RNI_2016_ADULT_MACRO_ENERGY_RANGES[macro]
    const kcalPerGram = ENERGY_KCAL_PER_GRAM[macro]
    ranges[macro] = {
      min: Math.max(0, targetCal) * minPct / kcalPerGram,
      max: Math.max(0, targetCal) * maxPct / kcalPerGram,
    }
    return ranges
  }, {} as Record<MacroKey, MacroGramRange>)
}
