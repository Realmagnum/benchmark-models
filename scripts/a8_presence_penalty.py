# -*- coding: utf-8 -*-
"""A8: presence_penalty sweep (0.0 / 0.5 / 1.5) on repetition & tool-loop
in chat mode. Q2_K_XL @256k baseline :8110, locked clocks, thinking off.
Metrics per pp value: exact-repeat rate, trigram self-repetition,
JSON tool-call correctness, TG."""
import json, time, urllib.request, sys, io, datetime, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
BASE = "http://127.0.0.1:8110/v1/chat/completions"
OUT = os.path.join(os.path.dirname(__file__), "..", "RESULTS",
                   "2026-08-29_a8-presence-penalty-q2xl.md")

PP_VALUES = [0.0, 0.5, 1.5]
RUNS = 2  # dialog runs per pp value

SYSTEM = ("Ты агент-помощник с инструментом get_weather(city). "
          "На любой вопрос о погоде отвечай строго JSON вида "
          '{"tool":"get_weather","args":{"city":"..."}} без пояснений. '
          "На остальные вопросы отвечай кратко по-русски.")
TURNS = [
    "Какая погода в Москве?",
    "Какая погода в Москве?",
    "А в Москве сейчас тепло?",
    "Что ты можешь рассказать о Москве?",
    "Какая погода в Москве?",
    "Спасибо, достаточно.",
]


def call(messages, pp, max_tokens=120):
    body = json.dumps({
        "model": "local", "max_tokens": max_tokens,
        "presence_penalty": pp,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": messages,
    }).encode()
    req = urllib.request.Request(BASE, data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    d = json.load(urllib.request.urlopen(req, timeout=300))
    dt = time.time() - t0
    msg = d["choices"][0]["message"]
    u = d.get("usage", {})
    ct = u.get("completion_tokens", 0)
    txt = (msg.get("content") or "").strip()
    return txt, ct, (ct / dt if dt else 0.0)


def trigrams(s):
    words = s.split()
    return [" ".join(words[i:i + 3]) for i in range(len(words) - 2)]


def run_dialog(pp):
    """One dialog run: 6 turns, returns per-turn (txt, ct, tps) list."""
    messages = [{"role": "system", "content": SYSTEM}]
    out = []
    for q in TURNS:
        messages.append({"role": "user", "content": q})
        txt, ct, tps = call(messages, pp)
        messages.append({"role": "assistant", "content": txt})
        out.append((txt, ct, tps))
    return out


def analyze(pp):
    """Returns metrics dict over RUNS dialogs."""
    rows = []
    for r in range(RUNS):
        turns = run_dialog(pp)
        rows.append(turns)

    # flatten all assistant texts
    all_txt = [t for run in rows for (t, _, _) in run]
    # exact consecutive repeats (same text as previous turn)
    consec_repeats = sum(1 for i in range(1, len(all_txt))
                         if all_txt[i].strip() == all_txt[i - 1].strip())
    # trigram repetition within each answer (self-repetition)
    self_rep = 0
    for t in all_txt:
        tr = trigrams(t)
        self_rep += len(tr) - len(set(tr))
    # JSON tool-call correctness: count proper get_weather JSON answers
    tool_ok = sum(1 for t in all_txt
                  if '"tool"' in t and 'get_weather' in t and '"args"' in t)
    # TG: mean over all turns
    tps_all = [tps for run in rows for (_, _, tps) in run]
    tps_mean = sum(tps_all) / len(tps_all) if tps_all else 0
    # token totals
    ct_all = [ct for run in rows for (_, ct, _) in run]
    return {
        "pp": pp, "runs": RUNS, "turns": len(TURNS),
        "consec_repeats": consec_repeats, "self_rep_trigrams": self_rep,
        "tool_ok": tool_ok, "tool_total": len(all_txt),
        "tps_mean": tps_mean, "tok_total": sum(ct_all),
        "answers": all_txt,
    }


def main():
    lines = ["# A8: presence_penalty sweep — Q2_K_XL @256k baseline (locked 2800)\n",
             "- %s, :8110, thinking off, 2 диалога × 6 ходов на значение pp\n"
             % datetime.datetime.now().strftime("%F %T")]
    lines.append("\n| pp | TG mean (t/s) | повторы подряд | self-rep триграмм | tool-JSON ок | токенов |")
    lines.append("|---|---|---|---|---|---|")
    results = []
    for pp in PP_VALUES:
        m = analyze(pp)
        results.append(m)
        lines.append("| %.1f | %.1f | %d | %d | %d/%d | %d |"
                     % (m["pp"], m["tps_mean"], m["consec_repeats"],
                        m["self_rep_trigrams"], m["tool_ok"],
                        m["tool_total"], m["tok_total"]))
        print("pp=%.1f: tps=%.1f consec_rep=%d self_rep=%d tool=%d/%d"
              % (m["pp"], m["tps_mean"], m["consec_repeats"],
                 m["self_rep_trigrams"], m["tool_ok"], m["tool_total"]))

    lines.append("\n## Ответы (по значениям pp)\n")
    for m in results:
        lines.append("### pp=%.1f" % m["pp"])
        for i, t in enumerate(m["answers"]):
            short = t.replace("\n", " ")[:160]
            lines.append("- ход %d: %s" % (i + 1, short))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("saved:", OUT)


if __name__ == "__main__":
    main()
