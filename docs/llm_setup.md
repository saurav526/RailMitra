# Gemini LLM Setup (Optional Fallback)

RailMitra uses rule-based NLU + `rapidfuzz` + `scikit-learn` as its primary intent and entity engine. An optional Gemini LLM fallback is scaffolded behind `LLM_ENABLED=false`.

## 1. Obtain a Free API Key
1. Open [Google AI Studio](https://aistudio.google.com/).
2. Sign in and click **Create API key**.
3. Check the current **Free Tier** model list in Google AI Studio (for example, a Flash or Flash-Lite model) and confirm its rate limits (RPM / RPD).

## 2. Configure Environment Variables
In your `.env` file:
```env
LLM_ENABLED=true
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.0-flash-lite
LLM_MAX_REQUESTS_PER_MINUTE=10
LLM_TIMEOUT_SECONDS=8.0
```
- **Never** commit `.env` or hardcode API keys in source files.
- Keep `LLM_MAX_REQUESTS_PER_MINUTE` conservative to stay within free-tier quotas.

## 3. Privacy & PII Warning
> **IMPORTANT**: On the Google AI Studio free tier, prompts and responses may be used by Google to improve its products.
>
> **Never send personal data**—such as phone numbers, passenger names, email addresses, or **10-digit PNR numbers**—to the LLM. Phase 4 must redact/strip all PII before invoking `GeminiClient.generate()`.
