---
title: Nutrition ML Worker
emoji: 🥗
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Nutrition ML Worker

FastAPI ML service với SBERT (Vietnamese), FAISS, scikit-learn và Gemini chatbot.

## Endpoints
- `GET /health` — health check
- `POST /predict` — food recommendations
- `POST /chat` — AI chatbot
- `POST /admin/train` — retrain models
