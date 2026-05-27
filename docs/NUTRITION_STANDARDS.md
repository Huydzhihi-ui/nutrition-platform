# Nutrition Standards

This project must separate controlled nutrition standards from product
heuristics and user-defined goals.

## Controlled calculations

### Adult macronutrient ranges

Current controlled scope: ordinary adult diet for Vietnamese users.

Source:

- Vietnam Ministry of Health and National Institute of Nutrition, 2016,
  `Nhu cau dinh duong khuyen nghi cho nguoi Viet Nam`, issued with
  Decision `2615/QD-BYT` on 2016-06-16.

Ranges used by the application:

| Macronutrient | Energy range |
| --- | --- |
| Protein | 13-20% |
| Carbohydrate / glucid | 55-65% |
| Fat / lipid | 20-25% |

These ranges are not automatically valid for children, pregnancy, lactation,
disease-specific diets or athlete/performance plans.

### Energy-to-gram conversion

Source:

- FAO/Codex general Atwater energy conversion factors.

Factors used by the application:

| Macronutrient | Factor |
| --- | --- |
| Protein | 4 kcal/g |
| Carbohydrate | 4 kcal/g |
| Fat | 9 kcal/g |

Derived macro ranges are calculated from the user's daily calorie goal:

```text
minimum_grams = target_kcal * minimum_energy_share / kcal_per_gram
maximum_grams = target_kcal * maximum_energy_share / kcal_per_gram
```

### Adult energy goal engine

Current controlled scope: adults `>= 18` with a complete profile. The engine is
not a pregnancy, lactation, paediatric, disease-specific or athlete plan.

Source:

- FAO/WHO/UNU, `Human energy requirements`, 2004, adult BMR equations retained
  in Table 5.2 and adult PAL lifestyle examples in section 5.

Rules used by the application:

- Adult BMR uses the FAO/WHO/UNU retained weight-based equations by gender and
  age band.
- Estimated TEE is `BMR * PAL`.
- PAL values are controlled app mappings to the report examples:
  `none/light = 1.53`, `moderate = 1.76`, `active = 2.25`.
- The computed calorie goal is maintenance energy only. `lose` and `gain`
  profile choices do not automatically apply a calorie deficit or surplus.
- A user may enter a one-day calorie override. That value is user-entered data,
  not a controlled clinical prescription.
- Current input guardrails reject non-positive profile measures, profile age
  outside `10..120`, and one-day calorie overrides outside the API's accepted
  range. These are software input limits, not medical safety thresholds.
- If no daily override exists and the profile cannot produce a controlled adult
  target, endpoints must return `target_cal = null` instead of a generic
  `2000 kcal` fallback.

## Calculations that still need policy review

- The sidebar health score is a product heuristic, not a Ministry of Health or
  WHO score.
- Meal-frequency scoring and fixed meal-type completeness are product
  heuristics.
- Food `health_score` imported from the local healthy-food CSV has no
  traceable scoring formula in this repository. User UI and user-facing
  recommendation ranking must not use it until provenance is documented.
- AI-predicted NutriScore is a model output and must not be described as a
  Vietnamese regulatory score.

## UI expression policy

Until a calculation has an approved source and controlled target population:

- Do not label it as a health diagnosis, clinical recommendation or Ministry of
  Health / WHO score.
- Use terms such as `estimate`, `tracking`, `algorithmic suggestion`,
  `internal data score` or `application threshold`.
- Show a medical disclaimer on user-facing application surfaces and exported
  reports.

Current UI wording changes:

| Internal field / feature | User-facing wording |
| --- | --- |
| `health_score` daily aggregate | `Diem theo doi dinh duong` |
| recommendation `score` | `Diem goi y` |
| calorie adherence threshold | `Ngay gan muc tieu` |
| chatbot | `Tro ly AI dinh duong` |
