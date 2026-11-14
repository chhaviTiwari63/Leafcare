"""Language model access. The LLM is OPTIONAL:
- With GROQ_API_KEY set (free at console.groq.com), advice is written and checked by the LLM.
- Without it, the app still works: advice is taken directly from the retrieved
  documents and only the banned-pesticide check runs.
"""
import os

from . import config


def llm_available():
    if config.LLM_BACKEND == "groq":
        return bool(os.getenv("GROQ_API_KEY"))
    return config.LLM_BACKEND == "ollama"


def ask_llm(prompt, system="You are a careful agricultural extension assistant.", temperature=0.0):
    if config.LLM_BACKEND == "groq":
        from groq import Groq
        client = Groq(api_key=os.environ["GROQ_API_KEY"])
        r = client.chat.completions.create(
            model=config.GROQ_MODEL, temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
        return r.choices[0].message.content.strip()
    import ollama
    r = ollama.chat(model=config.OLLAMA_MODEL, options={"temperature": temperature},
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
    return r["message"]["content"].strip()


LANGUAGES = {"en": "English", "hi": "Hindi", "mr": "Marathi", "ta": "Tamil", "te": "Telugu",
             "bn": "Bengali", "gu": "Gujarati", "kn": "Kannada", "pa": "Punjabi"}


def translate(text, lang):
    """Translate farmer-facing text. Returns the original if no LLM or English."""
    if lang == "en" or lang not in LANGUAGES or not llm_available() or not text:
        return text
    try:
        return ask_llm(f"Translate into simple {LANGUAGES[lang]} for a farmer. Keep the meaning, "
                       f"keep source names in square brackets unchanged. Reply with the translation only.\n\n{text}")
    except Exception:
        return text
