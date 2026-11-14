"""The decision logic of the system: the part that makes the paper novel.

Only numpy is needed, so this file runs anywhere (no GPU).

Pipeline for one leaf photo
1. ensemble()        average the 3 models' calibrated probabilities, measure agreement
2. route()           decide the road: "sure", "unsure" or "unknown"
3. choose_question() on the "unsure" road, pick the yes/no symptom question that
                     best separates the candidate diseases (highest information gain).
                     Only symptoms found in the RETRIEVED documents are allowed.
4. bayes_update()    combine the model's probabilities with the farmer's answer
5. repeat 3-4 (max 3 questions), then answer or abstain
"""
import csv

import numpy as np

# ---------------------------------------------------------------- basics

def softmax(logits, T=1.0):
    z = logits / T
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def fit_temperature(logits, labels):
    """Temperature scaling: find T that makes confidence honest on validation data."""
    best_T, best_nll = 1.0, np.inf
    # wide, log-spaced search: models trained with label smoothing are often UNDER-confident (T < 1)
    for T in np.exp(np.linspace(np.log(0.05), np.log(10.0), 300)):
        p = softmax(logits, T)
        nll = -np.mean(np.log(p[np.arange(len(labels)), labels] + 1e-12))
        if nll < best_nll:
            best_T, best_nll = T, nll
    return float(best_T)


def ece(probs, labels, n_bins=15):
    """Expected Calibration Error (lower = more honest confidence)."""
    conf, pred = probs.max(1), probs.argmax(1)
    correct = (pred == labels).astype(float)
    bins = np.linspace(0, 1, n_bins + 1)
    total = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            total += m.mean() * abs(correct[m].mean() - conf[m].mean())
    return float(total)


def entropy(p):
    p = np.clip(p, 1e-12, 1)
    return float(-(p * np.log2(p)).sum())


# ---------------------------------------------------------------- ensemble + router

def ensemble(prob_list):
    """prob_list: list of (N, C) arrays, one per model.
    Returns mean probabilities (N, C) and agreement (N,) = share of models
    whose top-1 class equals the ensemble's top-1 class."""
    stack = np.stack(prob_list)                    # (M, N, C)
    mean = stack.mean(0)
    top = mean.argmax(1)
    agree = (stack.argmax(2) == top[None, :]).mean(0)
    return mean, agree


def route(max_prob, agree, th):
    """th = {"unknown": float, "sure": float}."""
    if max_prob < th["unknown"]:
        return "unknown"
    if agree == 1.0 and max_prob >= th["sure"]:
        return "sure"
    return "unsure"


def tune_thresholds(mean, agree, labels, is_unknown, target_sure_acc=0.97):
    """Pick thresholds on VALIDATION data only.
    - unknown threshold: the one that best separates unknown-class images from
      known-class images (maximises Youden's J = TPR - FPR).
    - sure threshold: the lowest value where 'sure' answers reach the target accuracy."""
    conf = mean.max(1)
    pred = mean.argmax(1)
    known = ~is_unknown
    # Candidate cut-offs come from the data itself (quantiles of the confidence), so a
    # cut-off can never get stuck at the edge of a fixed grid (e.g. 0.90 or 0.99).
    cands = np.unique(np.concatenate([np.quantile(conf, np.linspace(0, 1, 401)),
                                      np.arange(0.20, 1.0, 0.01)]))
    best_u, best_j = 0.0, -1
    for t in cands:
        tpr = (conf[is_unknown] < t).mean() if is_unknown.any() else 0
        fpr = (conf[known] < t).mean()
        if tpr - fpr > best_j:
            best_u, best_j = float(t), tpr - fpr
    # sure: lowest cut-off (>= unknown cut-off) whose "sure" answers reach the target accuracy;
    # unknown-class images answered "sure" count as errors.
    min_n = max(20, int(0.02 * len(conf)))
    best_s, best_acc, fallback = None, -1.0, None
    for t in cands[cands >= best_u]:
        m = (agree == 1.0) & (conf >= t)
        n = m.sum()
        if n < min_n:
            break
        acc = ((pred == labels) & known & m).sum() / n
        if acc >= target_sure_acc:
            best_s = float(t)
            break
        if acc > best_acc:
            best_acc, fallback = acc, float(t)
    if best_s is None:
        # target not reachable (common on field photos): use the most accurate cut-off found
        best_s = fallback if fallback is not None else 0.999
        print(f"  note: 'sure' accuracy target {target_sure_acc:.0%} not reachable; "
              f"best was {best_acc:.1%} at cut-off {best_s:.4f}")
    return {"unknown": round(best_u, 4), "sure": round(best_s, 4)}


# ---------------------------------------------------------------- symptom knowledge

class SymptomTable:
    """P(symptom = yes | disease), from knowledge/symptom_table.csv."""

    def __init__(self, table_csv, questions_csv):
        rows = list(csv.DictReader(open(table_csv, encoding="utf-8")))
        self.symptoms = [k for k in rows[0] if k != "disease"]
        self.diseases = [r["disease"] for r in rows]
        self.P = np.array([[float(r[s]) for s in self.symptoms] for r in rows])
        self.P = np.clip(self.P, 0.02, 0.98)       # never fully certain
        q = list(csv.DictReader(open(questions_csv, encoding="utf-8")))
        self.question = {r["symptom"]: r["question"] for r in q}
        self.keywords = {r["symptom"]: [k.strip().lower() for k in r["keywords"].split(";")] for r in q}

    def column(self, symptom, class_names):
        """P(yes | disease) for each model class, in the model's class order."""
        j = self.symptoms.index(symptom)
        idx = {d: i for i, d in enumerate(self.diseases)}
        return np.array([self.P[idx[c], j] if c in idx else 0.5 for c in class_names])

    def symptoms_in_text(self, text):
        """Symptoms whose keywords appear in retrieved documents."""
        t = text.lower()
        return [s for s in self.symptoms if any(k and k in t for k in self.keywords[s])]


def bayes_update(probs, p_yes, answer):
    """answer: 'yes', 'no' or 'not sure'. p_yes: P(yes | disease) per class."""
    if answer == "yes":
        post = probs * p_yes
    elif answer == "no":
        post = probs * (1 - p_yes)
    else:
        return probs
    return post / post.sum()


def information_gain(probs, p_yes):
    """How much a yes/no answer is expected to reduce uncertainty (bits)."""
    py = float((probs * p_yes).sum())
    if py <= 0 or py >= 1:
        return 0.0
    post_yes = probs * p_yes / py
    post_no = probs * (1 - p_yes) / (1 - py)
    return entropy(probs) - (py * entropy(post_yes) + (1 - py) * entropy(post_no))


def choose_question(probs, table, class_names, allowed, asked, top_n=3):
    """Pick the allowed symptom with the highest information gain over the top-n diseases."""
    focus = np.zeros_like(probs)
    top = probs.argsort()[::-1][:top_n]
    focus[top] = probs[top]
    focus /= focus.sum()
    best, best_ig = None, 0.0
    for s in allowed:
        if s in asked:
            continue
        ig = information_gain(focus, table.column(s, class_names))
        if ig > best_ig:
            best, best_ig = s, ig
    return best, best_ig


# ---------------------------------------------------------------- simulated farmer

class SimulatedFarmer:
    """Answers from the TRUE disease's symptom probabilities, with random mistakes."""

    def __init__(self, table, true_disease, error_rate=0.10, rng=None):
        self.table, self.true, self.err = table, true_disease, error_rate
        self.rng = rng or np.random.default_rng(0)

    def answer(self, symptom):
        if self.true not in self.table.diseases:
            return "not sure"
        p = self.table.P[self.table.diseases.index(self.true), self.table.symptoms.index(symptom)]
        yes = self.rng.random() < p
        if self.rng.random() < self.err:
            yes = not yes
        return "yes" if yes else "no"


# ---------------------------------------------------------------- one full case

def diagnose(probs, agree, class_names, th, table, answer_fn, retrieve_fn=None,
             max_questions=3, post_threshold=0.80, use_questions=True,
             abstain_unknown=True, abstain_unsure=True, min_questions=1):
    """Run the full decision process for one image.

    answer_fn(symptom) -> 'yes' / 'no' / 'not sure'
    retrieve_fn(list_of_disease_names) -> retrieved text (RAG). If None, all symptoms allowed.
    Returns dict with road, final decision ('answer' or 'abstain'), predicted class, questions asked.
    """
    road = route(probs.max(), agree, th)
    log = {"road": road, "questions": [], "start_probs": probs.copy()}

    if road == "unknown" and abstain_unknown:
        return {**log, "decision": "abstain", "pred": None, "final_probs": probs}
    if road == "sure" or (not use_questions and not abstain_unsure):
        return {**log, "decision": "answer", "pred": int(probs.argmax()), "final_probs": probs}

    # Unsure road: retrieval-driven questioning
    top = probs.argsort()[::-1][:3]
    if retrieve_fn is not None:
        text = retrieve_fn([class_names[i] for i in top])
        allowed = table.symptoms_in_text(text) or table.symptoms
    else:
        allowed = table.symptoms
    p = probs.copy()
    asked = []
    for _ in range(max_questions if use_questions else 0):
        # The unsure road always asks at least `min_questions` questions, because models that
        # disagree can still be confidently wrong.
        if p.max() >= post_threshold and len(asked) >= min_questions:
            break
        s, ig = choose_question(p, table, class_names, allowed, asked)
        if s is None or ig < 0.01:
            break
        a = answer_fn(s)
        asked.append(s)
        log["questions"].append((s, a, round(ig, 3)))
        p = bayes_update(p, table.column(s, class_names), a)

    if p.max() >= post_threshold or not abstain_unsure:
        return {**log, "decision": "answer", "pred": int(p.argmax()), "final_probs": p}
    return {**log, "decision": "abstain", "pred": None, "final_probs": p}