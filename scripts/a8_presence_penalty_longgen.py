# -*- coding: utf-8 -*-
"""A8 доп: провокационный тест повторений на длинной генерации.
Один и тот же промпт «перечисли города» (модели склонны повторяться)
при presence_penalty 0.0 vs 1.5. Метрика: self-repetition n-грамм."""
import json, time, urllib.request, sys, io, datetime, os

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
BASE = "http://127.0.0.1:8110/v1/chat/completions"
OUT = os.path.join(os.path.dirname(__file__), "..", "RESULTS",
                   "2026-08-29_a8-presence-penalty-longgen-q2xl.md")

PROMPT = ("Перечисли 40 крупных городов России по одному на строку, "
          "только названия, без нумерации и пояснений.")
MAX_TOK = 400


def call(pp):
    body = json.dumps({
        "model": "local", "max_tokens": MAX_TOK, "temperature": 0.9,
        "presence_penalty": pp,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [{"role": "user", "content": PROMPT}],
    }).encode()
    req = urllib.request.Request(BASE, data=body,
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    d = json.load(urllib.request.urlopen(req, timeout=300))
    dt = time.time() - t0
    u = d.get("usage", {})
    ct = u.get("completion_tokens", 0)
    return (d["choices"][0]["message"].get("content") or "").strip(), ct, ct / dt


def ngrams(words, n):
    return [" ".join(words[i:i + n]) for i in range(len(words) - n + 1)]


def rep_metrics(txt):
    words = txt.split()
    out = {"words": len(words)}
    for n in (2, 3, 4):
        g = ngrams(words, n)
        out["n%d_total" % n] = len(g)
        out["n%d_dup" % n] = len(g) - len(set(g))
    return out


def main():
    lines = ["# A8 доп: presence_penalty на длинной генерации — Q2_K_XL baseline\n",
             "- %s, :8110, thinking off, t=0.9, max_tokens=%d, 3 прогона/pp\n"
             % (datetime.datetime.now().strftime("%F %T"), MAX_TOK)]
    lines.append("\n| pp | токенов | TG (t/s) | слов | dup биграмм | dup триграмм | dup 4-грамм |")
    lines.append("|---|---|---|---|---|---|---|")
    for pp in (0.0, 1.5):
        for r in range(3):
            txt, ct, tps = call(pp)
            m = rep_metrics(txt)
            lines.append("| %.1f | %d | %.1f | %d | %d | %d | %d |"
                         % (pp, ct, tps, m["words"], m["n2_dup"],
                            m["n3_dup"], m["n4_dup"]))
            print("pp=%.1f run%d: tok=%d tps=%.1f dup2=%d dup3=%d dup4=%d"
                  % (pp, r + 1, ct, tps, m["n2_dup"], m["n3_dup"], m["n4_dup"]))
            lines.append("\n<details><summary>pp=%.1f run%d (%d ток)</summary>\n\n```\n%s\n```\n</details>"
                         % (pp, r + 1, ct, txt[:1200]))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("saved:", OUT)


if __name__ == "__main__":
    main()
