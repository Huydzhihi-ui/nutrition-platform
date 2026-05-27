"""Versioned nutrition standards used by calculation code.

The initial controlled scope is the adult macronutrient distribution range from
Vietnam MOH / National Institute of Nutrition 2016 and FAO/Codex general
Atwater energy factors.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GramRange:
    minimum: float
    maximum: float


# Vietnam MOH / National Institute of Nutrition, 2016:
# "Nhu cau dinh duong khuyen nghi cho nguoi Viet Nam".
# Controlled scope here: ordinary adult diet only. Pregnancy, lactation,
# children, disease-specific diets and athlete plans need separate profiles.
VN_RNI_2016_ADULT_MACRO_ENERGY_RANGES = {
    "protein": (0.13, 0.20),
    "carbs": (0.55, 0.65),
    "fat": (0.20, 0.25),
}

# General Atwater factors used by Codex/FAO for metabolisable energy.
ENERGY_KCAL_PER_GRAM = {
    "protein": 4.0,
    "carbs": 4.0,
    "fat": 9.0,
}


def adult_macro_gram_ranges(target_cal: float) -> dict[str, GramRange]:
    """Return VN RNI 2016 adult macro ranges derived from daily energy."""
    energy = max(float(target_cal), 0.0)
    return {
        macro: GramRange(
            minimum=energy * energy_range[0] / ENERGY_KCAL_PER_GRAM[macro],
            maximum=energy * energy_range[1] / ENERGY_KCAL_PER_GRAM[macro],
        )
        for macro, energy_range in VN_RNI_2016_ADULT_MACRO_ENERGY_RANGES.items()
    }
