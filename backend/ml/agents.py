"""The AI agents of the paper, as plain functions on a shared `state` dict.

    router -> sure    -> advisor -> checker -> answer
           -> unsure  -> question agent -> (farmer answers, Bayes update) -> ... -> advisor / abstain
           -> unknown -> abstain (goes to the expert queue in the app)

pipeline.py runs them step by step, pausing whenever the farmer must answer a question.
"""
import json
import os
import re

import numpy as np

from . import config
from .core import SymptomTable, bayes_update, choose_question, route
from .llm import ask_llm, llm_available
from .rag import Retriever, index_exists, build_index, readable

TABLE = SymptomTable(config.SYMPTOM_TABLE, config.SYMPTOM_QUESTIONS)
_RETRIEVER = None


def retriever():
    global _RETRIEVER
    if _RETRIEVER is None:
        if not index_exists():
            build_index()
        _RETRIEVER = Retriever()
    return _RETRIEVER


def reload_knowledge():
    """Called after an admin changes the documents or the symptom table."""
    global _RETRIEVER, TABLE
    build_index()
    _RETRIEVER = None
    TABLE = SymptomTable(config.SYMPTOM_TABLE, config.SYMPTOM_QUESTIONS)


def banned_list():
    lines = open(config.BANNED_LIST, encoding="utf-8").read().splitlines()
    return [l.strip().lower() for l in lines if l.strip() and not l.startswith("#")]


# ------------------------------------------------------------------ 3. router agent

def router_agent(state):
    p = np.array(state["probs"])
    return {"road": route(p.max(), state["agree"], state["thresholds"])}


# ------------------------------------------------------------------ 4. question agent

def question_agent(state):
    """Retrieval-driven question: RAG fetches symptom passages for the top-3 diseases;
    only symptoms found there are allowed; the one with the highest information gain is asked."""
    p = np.array(state["probs"])
    classes = state["classes"]
    top = [classes[i] for i in p.argsort()[::-1][:3]]
    text = retriever().symptoms_text(top)
    allowed = TABLE.symptoms_in_text(text) or TABLE.symptoms
    asked = [q["symptom"] for q in state.get("questions", [])]
    symptom, ig = choose_question(p, TABLE, classes, allowed, asked)
    if symptom is None or ig < 0.01:
        return {"pending": None, "no_more": True}
    return {"pending": {"symptom": symptom, "question": TABLE.question[symptom],
                        "info_gain": round(float(ig), 3),
                        "retrieved_from": sorted({c for c in top})}}


def update_with_answer(state, answer):
    """Bayes rule: new probability = model probability x P(answer | disease)."""
    pend = state["pending"]
    p = bayes_update(np.array(state["probs"]), TABLE.column(pend["symptom"], state["classes"]), answer)
    q = {"symptom": pend["symptom"], "question": pend["question"], "answer": answer,
         "info_gain": pend["info_gain"]}
    return {"probs": p.tolist(), "pending": None, "questions": state.get("questions", []) + [q]}


# ------------------------------------------------------------------ abstain

ABSTAIN_TEXT = (
    "I am not confident about this leaf. It may be a disease I was not trained on, a nutrient or "
    "water problem, or the photo may be unclear. Your case has been sent to an agriculture expert. "
    "Meanwhile, you can take a clearer photo of a single leaf in daylight, or show the plant to your "
    "local agriculture officer / KVK.")


def abstain_agent(state):
    return {"decision": "abstain", "advice": ABSTAIN_TEXT}


# ------------------------------------------------------------------ 5. advisor agent

def _management_section(source_file):
    path = os.path.join(config.KNOWLEDGE_DIR, source_file)
    text = open(path, encoding="utf-8").read()
    m = re.search(r"##\s*Management[^\n]*\n(.*?)(\n##\s|\Z)", text, re.S | re.I)
    return (m.group(1) if m else text).strip()


def advisor_agent(state):
    p = np.array(state["probs"])
    disease = state["classes"][int(p.argmax())]
    name = readable(disease)
    if "healthy" in name:
        return {"decision": "answer", "disease": disease, "context": [],
                "advice": "No disease was detected on this leaf. Keep checking the lower leaves every week."}
    hits = retriever().search(f"{name} management treatment control", k=6)
    own = [h for h in hits if name in h["text"].splitlines()[0].lower()] or hits
    context = own[:config.TOP_K]

    if not llm_available():
        # No LLM: give the trusted document text directly (still grounded, IPM order kept).
        src = context[0]["source"]
        return {"decision": "answer", "disease": disease, "context": context,
                "advice": _management_section(src)}

    ctx = "\n\n".join(f"[{h['source']}]\n{h['text']}" for h in context)
    prompt = (
        f"Diagnosis: tomato {name} (confidence {p.max():.0%}).\n"
        "Using ONLY the context below, write advice for a smallholder farmer in simple words, "
        "under 150 words. Order: 1) cultural steps, 2) biological options, 3) chemical only if needed. "
        "Do not name any product, dose or chemical that is not in the context. "
        "End each point with its source in square brackets.\n\n"
        f"CONTEXT:\n{ctx}")
    problems = state.get("check") or {}
    if problems.get("unsupported") or problems.get("banned"):
        prompt += ("\n\nYour previous answer had these problems; do not repeat them: "
                   f"unsupported={problems.get('unsupported')} banned={problems.get('banned')}")
    try:
        advice = ask_llm(prompt)
    except Exception as e:  # rate limit, network error, bad key...: never show an error to the farmer
        print(f"[advisor] LLM failed ({type(e).__name__}); using the document text instead")
        return {"decision": "answer", "disease": disease, "context": context,
                "advice": _management_section(context[0]["source"]), "llm_failed": True}
    return {"decision": "answer", "disease": disease, "context": context, "advice": advice}


# ------------------------------------------------------------------ 6. checker agent

def _remove_banned(advice, found):
    for b in found:
        advice = re.sub(rf"[^.\n]*\b{re.escape(b)}\b[^.\n]*[.\n]?", "", advice, flags=re.I)
    return advice.strip()


def checker_agent(state):
    """1) no banned pesticide names  2) every sentence supported by the retrieved context (LLM)."""
    advice = state["advice"]
    if not state.get("context"):
        return {"check": {"banned": [], "unsupported": [], "grounding_checked": False}}
    found = [b for b in banned_list() if re.search(rf"\b{re.escape(b)}\b", advice.lower())]

    if not llm_available() or state.get("llm_failed"):
        out = {"check": {"banned": found, "unsupported": [], "grounding_checked": False,
                         "action": "removed" if found else None}}
        if found:
            out["advice"] = _remove_banned(advice, found)
        return out

    ctx = "\n\n".join(h["text"] for h in state["context"])
    try:
        verdict = ask_llm(
            "List every sentence of the ADVICE that is NOT supported by the CONTEXT. "
            'Reply in JSON only: {"unsupported": ["sentence", ...]}. Use an empty list if all are supported.\n\n'
            f"CONTEXT:\n{ctx}\n\nADVICE:\n{advice}")
    except Exception as e:  # cannot check grounding now: still remove banned pesticides, never fail
        print(f"[checker] LLM failed ({type(e).__name__}); only the banned-pesticide check was done")
        out = {"check": {"banned": found, "unsupported": [], "grounding_checked": False,
                         "action": "removed" if found else None}}
        if found:
            out["advice"] = _remove_banned(advice, found)
        return out
    try:
        unsupported = json.loads(re.search(r"\{.*\}", verdict, re.S).group(0)).get("unsupported", [])
    except Exception:
        unsupported = []
    report = {"banned": found, "unsupported": unsupported, "grounding_checked": True}
    if (found or unsupported) and state.get("check_rounds", 0) >= 1:
        for s in unsupported:
            advice = advice.replace(s, "")
        return {"advice": _remove_banned(advice, found), "check": report | {"action": "removed"}}
    return {"check": report, "check_rounds": state.get("check_rounds", 0) + 1}


def needs_rewrite(state):
    c = state.get("check", {})
    return bool((c.get("banned") or c.get("unsupported")) and c.get("action") != "removed")
