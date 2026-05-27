"""Chatbot helpers: Smart Fridge NLP + Recipe ingredient suggestion via Gemini.

The main nutrition chatbot is now handled by the external Dietitian AI service
(DietitianAIClient in the backend). This module only serves:
  1. smart_fridge()    — Vietnamese keyword matching against local foods DB
  2. suggest_recipe()  — Gemini prompt to suggest ingredients for a Vietnamese dish
"""
from __future__ import annotations

import json
from typing import Any

import google.generativeai as genai
import pandas as pd
from loguru import logger

from app.core.config import settings
from app.core.state import state


def configure_gemini() -> None:
    if not settings.GEMINI_API_KEY:
        logger.warning("⚠️ GEMINI_API_KEY not set - recipe suggestion will fail at runtime")
        return
    genai.configure(api_key=settings.GEMINI_API_KEY)


def smart_fridge(text: str, max_cal: float = 500) -> dict[str, Any]:
    """NLP smart-fridge: parse Vietnamese ingredient list -> match foods."""
    if state.foods_df is None or state.foods_df.empty:
        raise RuntimeError("Foods data not loaded")

    KW = {
        "gà": "chicken", "bò": "beef", "heo": "pork", "lợn": "pork", "cá": "fish",
        "tôm": "shrimp", "trứng": "egg", "sữa": "milk", "cơm": "rice",
        "khoai tây": "potato", "cà chua": "tomato", "rau bina": "spinach",
        "chuối": "banana", "táo": "apple", "bí": "squash", "đậu": "bean",
    }
    extracted = [en for vn, en in KW.items() if vn in text.lower()]
    if not extracted:
        return {"matched_keywords": [], "candidates": [], "reason": "Không nhận diện được nguyên liệu."}

    df = state.foods_df.copy()
    df = df[df["calories"].fillna(99999) <= max_cal]
    df["__match_count"] = df["food_name"].str.lower().apply(
        lambda x: sum(1 for k in extracted if k in (x or ""))
    )
    df = df[df["__match_count"] > 0].sort_values("__match_count", ascending=False).head(5)

    return {
        "matched_keywords": extracted,
        "candidates": [
            {"food_id": int(r["id"]), "food_name": r["food_name"], "calories": float(r["calories"])}
            for _, r in df.iterrows()
        ],
    }


# ============================================================================
# Recipe ingredient suggestion (Vietnamese dish → typical ingredients via Gemini)
# ============================================================================

RECIPE_SUGGEST_PROMPT = """Bạn là chuyên gia ẩm thực Việt Nam. Người dùng muốn nấu món "{dish}".

Liệt kê 4-8 nguyên liệu chính điển hình cho món này, kèm khối lượng ước tính
cho 1 phần ăn 1 người (gam). Trả về CHÍNH XÁC theo format JSON sau, KHÔNG kèm markdown:

{{
  "ingredients": [
    {{"name": "Tên nguyên liệu tiếng Việt", "estimated_grams": 200, "note": null}},
    ...
  ],
  "estimated_total_calories": 450,
  "cooking_note": "Ghi chú nấu ngắn gọn"
}}

Quy tắc:
- name: tiếng Việt, không viết hoa toàn bộ
- estimated_grams: số nguyên hoặc thập phân, đơn vị gram
- estimated_total_calories: tổng calo ước cho 1 phần
- cooking_note: 1 câu ngắn về cách nấu chính
- KHÔNG bao gồm gia vị quá nhỏ (<3g) như tiêu, bột ngọt
- TRẢ JSON THUẦN, không kèm code block"""


def suggest_recipe(dish_name: str) -> dict:
    """Use Gemini to suggest typical ingredients for a Vietnamese dish."""
    if not settings.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY not configured")

    model = genai.GenerativeModel(model_name=settings.GEMINI_MODEL)
    prompt = RECIPE_SUGGEST_PROMPT.format(dish=dish_name)
    resp = model.generate_content(prompt)
    raw = (resp.text or "").strip()

    # Strip markdown code fences if Gemini wraps despite instruction
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.rsplit("```", 1)[0]
    raw = raw.strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error(f"Gemini returned non-JSON: {raw[:200]}")
        raise RuntimeError(f"Gemini response was not valid JSON: {e}")

    return {
        "dish_name": dish_name,
        "ingredients": data.get("ingredients", []),
        "estimated_total_calories": data.get("estimated_total_calories"),
        "cooking_note": data.get("cooking_note"),
    }
