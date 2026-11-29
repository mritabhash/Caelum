# Integrating a fine-tuned Qwen model

No UI or backend rebuild is needed. Qwen is served behind an OpenAI-compatible endpoint, and the existing `OpenAICompatibleProvider` talks to it.

## 1. Serve the model

```bash
# vLLM (GPU server)
vllm serve /models/caelum-qwen-astrologer \
  --served-model-name caelum/qwen-astrologer \
  --enable-auto-tool-choice --tool-call-parser hermes \
  --max-model-len 32768 --port 8000

# SGLang
python -m sglang.launch_server --model-path /models/caelum-qwen-astrologer --port 30000 --tool-call-parser qwen25

# Ollama (local development)
ollama pull qwen2.5:7b-instruct && ollama serve
```

The provider sends tools in OpenAI `tools` format. Use a server tool-call parser that matches the chat template your fine-tune was trained with.

## 2. Register it (no redeploy)

```bash
curl -X PUT https://your-host/api/admin/ai-config -H 'content-type: application/json' --cookie "caelum_session=…" -d '{
  "models": [
    {"id": "qwen-v1", "provider": "qwen", "base_url": "http://gpu-1:8000/v1", "model": "caelum/qwen-astrologer",
     "api_key_env": "QWEN_API_KEY", "weight": 10, "supports_tools": true, "max_context_tokens": 32768},
    {"id": "hosted", "provider": "openai", "model": "gpt-4o-mini", "api_key_env": "AI_API_KEY", "weight": 90}
  ],
  "fallback_ids": ["hosted", "mock-dev"],
  "prompt_version": "astrologer_v1",
  "settings": {"temperature": 0.6, "max_output_tokens": 900, "context_window": 16000, "timeout_seconds": 45}
}'
```

- `weight` gives a deterministic per-user rollout (10% here). Raise it step by step.
- `fallback_ids` are tried if the chosen model errors before streaming any text.
- Keys are read from the named environment variable and are never stored in the database.
- Every change is recorded in the audit log, and every reply records the provider, model and prompt version.

## 3. What the model receives

- A system prompt (`services/ai/caelum_ai/prompts/astrologer_v1.md`) with voice, language and tradition rules.
- `<chart_data>`: compact, engine-computed JSON (see `context.py`).
- Tools: `get_transits`, `get_panchang`, `get_upcoming_events`, `get_compatibility`, `list_profiles`.
- Retrieved passages when `retrieval_enabled` is set.

Train the fine-tune on this exact format so behaviour at inference matches training. Add a new prompt file (`astrologer_v2.md`) instead of editing v1.

## 4. Training data (Phase 5)

- Use only conversations from users whose latest `consents.training_data` row is granted, and only after human review and removal of personal details.
- Export JSONL in chat format for SFT (`{"messages": [...]}`) and preference pairs for DPO (`{"prompt", "chosen", "rejected"}`).
- Keep `<chart_data>` values from the engine, never from model output.
- The schema has message feedback (±1) to seed preference data. Dataset versioning and provenance tables come in Phase 5.

## 5. Multilingual and Bengali variants

`LANGUAGE_NAMES` in `prompt_store.py` already includes `bn-IN` (Kolkata) and `bn-BD` (Bangladesh). Add the variant to the user's language preference once the model supports the distinction.
