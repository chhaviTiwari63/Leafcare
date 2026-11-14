"""Runs the paper's pipeline step by step for the web app.

start(image)          -> detector + ensemble + router, then advances as far as it can
answer(state, reply)  -> Bayes update with the farmer's answer, then advances again

`advance` stops when:
  status = "asking"     a question is waiting for the farmer
  status = "answered"   advice is ready (advisor + checker done)
  status = "abstained"  the system said "I don't know" (case goes to the expert queue)
"""
import numpy as np

from . import config
from .agents import (abstain_agent, advisor_agent, checker_agent, needs_rewrite, question_agent,
                     router_agent, update_with_answer)
from .detector import get_detector


def start(image_path, heatmap_path=None):
    det = get_detector()
    out = det.predict(image_path, heatmap_path)
    state = {
        "classes": list(det.classes),
        "thresholds": dict(det.thresholds),
        "start_probs": out["probs"].tolist(),
        "probs": out["probs"].tolist(),
        "agree": out["agree"],
        "per_model": {m: det.classes[i] for m, i in out["per_model"].items()},
        "questions": [],
        "demo": det.demo,
    }
    state.update(router_agent(state))
    return advance(state)


def answer(state, reply):
    if state.get("status") != "asking" or not state.get("pending"):
        raise ValueError("This diagnosis is not waiting for an answer.")
    if reply not in ("yes", "no", "not sure"):
        raise ValueError("Answer must be 'yes', 'no' or 'not sure'.")
    state.update(update_with_answer(state, reply))
    return advance(state)


def advance(state):
    road = state["road"]
    if road == "unknown":
        return _abstain(state)
    if road == "unsure":
        p = np.array(state["probs"])
        asked = len(state["questions"])
        confident = p.max() >= config.POSTERIOR_ANSWER_THRESHOLD
        # The unsure road always asks at least MIN_QUESTIONS_WHEN_UNSURE questions:
        # models that disagree can still be confidently wrong (e.g. a healthy leaf called late blight).
        if asked >= config.MIN_QUESTIONS_WHEN_UNSURE and confident:
            return _give_advice(state)
        if asked >= config.MAX_QUESTIONS or state.get("no_more"):
            return _give_advice(state) if confident else _abstain(state)
        state.update(question_agent(state))
        if state.get("pending"):
            state["status"] = "asking"
            return state
        return _give_advice(state) if confident else _abstain(state)
    return _give_advice(state)


def _give_advice(state):
    for _ in range(2):                      # advisor -> checker, at most one rewrite
        state.update(advisor_agent(state))
        state.update(checker_agent(state))
        if not needs_rewrite(state):
            break
    state["status"] = "answered"
    state["context"] = [{"source": h["source"], "id": h["id"]} for h in state.get("context", [])]
    return state


def _abstain(state):
    state.update(abstain_agent(state))
    state["status"] = "abstained"
    return state
