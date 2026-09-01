# -*- coding: utf-8 -*-
"""E1 fair A/B: old build (build-cu12) vs new build (build-cu12-e1).
Identical flags, cold start, 5 runs each, q4_0 KV, 4096 ctx, -np 1, MTP n3.
"""
import json, os, subprocess, sys, time, urllib.request

PORT = 8110
BASE = "http://127.0.0.1:%d" % PORT
OLD = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
NEW = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12-e1\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
LOGDIR = r"D:\!Projects\benchmark-models\scripts"
OUT = os.path.join(LOGDIR, "e1_fair_ab.jsonl")
RUNS = 5
NMAX = 3

LONG = ("Информационные технологии развиваются стремительными темпами. "
        "Современные системы обработки данных требуют всё более эффективных алгоритмов, "
        "способных работать с огромными объёмами информации в реальном времени. "
        "Нейронные сети, лежащие в основе современных языковых моделей, "
        "прошли долгий путь эволюции от простых перцептронов до трансформеров "
        "с миллиардами параметров. Ключевым достижением последних лет стало создание "
        "гибридных архитектур, сочетающих линейную и полную механизмы внимания, "
        "что позволяет обрабатывать длинные последовательности без квадратичного роста "
        "вычислительных затрат. Такие модели находят применение в самых разных областях: "
        "от автоматического перевода и анализа документов до написания программного кода "
        "и автономного управления агентами. Особый интерес представляет оптимизация "
        "инференса на потребительских видеокартах, где ограничения памяти требуют "
        "применения методов квантования весов и кэша ключей-значений. Разработчики "
        "продолжают искать компромисс между точностью, скоростью и требованиями к памяти, "
        "а появление новых форматов представления данных открывает дополнительные "
        "возможности для локального запуска всё более крупных моделей.") * 3

def http(path, payload=None, timeout=900):
    req = urllib.request.Request(BASE + path)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def kill_server():
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % PORT in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    if pids:
        time.sleep(5)

def start_server(binary, label):
    logf = open(os.path.join(LOGDIR, "e1_ab_%s.log" % label), "w", encoding="utf-8")
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [binary, "-m", MODEL, "--alias", label,
            "-ngl", "999", "-c", "4096", "-np", "1",
            "-ctk", "q4_0", "-ctv", "q4_0", "-fa", "on", "-t", "12",
            "-b", "2048", "-ub", "512",
            "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", str(NMAX),
            "--chat-template-kwargs", '{"enable_thinking":false}',
            "--host", "127.0.0.1", "--port", str(PORT)]
    subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
    for _ in range(240):
        time.sleep(5)
        try:
            http("/health", timeout=5)
            return True
        except Exception:
            pass
    return False

def measure(tag, prompt, n_predict):
    res = http("/completion", {"prompt": prompt, "n_predict": n_predict,
                               "cache_prompt": False, "temperature": 0.0}, timeout=1200)
    t = res.get("timings", {})
    return {"tag": tag, "prompt_n": t.get("prompt_n"), "pred_n": t.get("predicted_n"),
            "tg": round(t.get("predicted_per_second", 0), 2),
            "pp": round(t.get("prompt_per_second", 0), 2),
            "stop_type": res.get("stop_type")}

def main():
    subprocess.run(["nvidia-smi", "--lock-gpu-clocks=2800"], capture_output=True)
    print("clocks locked", flush=True)
    marker = "E1AB_%d%d" % (os.getpid(), int(time.time()))
    pref = marker + ". " + LONG
    for label, binary in [("old", OLD), ("new", NEW)]:
        print("=== %s build ===" % label, flush=True)
        kill_server()
        ok = start_server(binary, label)
        if not ok:
            rec = {"label": label, "error": "server_not_ready"}
            print(json.dumps(rec, ensure_ascii=False), flush=True)
            open(OUT, "a", encoding="utf-8").write(json.dumps(rec) + "\n")
            continue
        time.sleep(5)
        for i in range(RUNS):
            try:
                m = measure("%s-run%d-pp" % (label, i), pref, 32)
                m["label"] = label; m["run"] = i; m["phase"] = "pp"
                print(json.dumps(m, ensure_ascii=False), flush=True)
                open(OUT, "a", encoding="utf-8").write(json.dumps(m) + "\n")
                m2 = measure("%s-run%d-tg" % (label, i), "Напиши краткое эссе о пользе чтения.\n", 200)
                m2["label"] = label; m2["run"] = i; m2["phase"] = "tg"
                print(json.dumps(m2, ensure_ascii=False), flush=True)
                open(OUT, "a", encoding="utf-8").write(json.dumps(m2) + "\n")
            except Exception as e:
                print("measure error:", repr(e), flush=True)
        kill_server()
    print("E1 FAIR A/B DONE", flush=True)

if __name__ == "__main__":
    main()
