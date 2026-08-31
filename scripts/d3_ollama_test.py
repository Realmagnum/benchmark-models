# -*- coding: utf-8 -*-
"""D3: ollama-референс vs llama.cpp на ОДНОЙ модели granite-4.2-8b-G-Q5 (locked клок).
Референс llama.cpp (C12, 2026-08-29, билд 50f068f, locked 2800): PP 1960 t/s, TG 46.2 t/s @d0,
1 слот 65536, q4_0 KV. Ollama 0.24.0 НЕ грузит qwen3next-MTP (ГРАБЛИ №22) -> dense granite.
Методика: ollama serve (OLLAMA_MODELS на D:, num_threads 12) -> create из GGUF -> /api/generate
d0 (~300 ток, num_ctx 4096) и 32k (num_ctx 32768), 2 прогона, keep_alive=-1.
Внимание: временно останавливает baseline :8110; возврат - restart_baseline_newbuild.py.
"""
import json, os, subprocess, sys, time, urllib.request, socket

PORT = 11434
BASE = "http://127.0.0.1:%d" % PORT
GGUF = r"D:/LMStudio/models/darioooooo0o/granite-4.2-8b-G-Q5-GGUF/granite-4.2-8b-G-Q5-Q5_K_M.gguf"
MODELS_DIR = r"D:\!Projects\benchmark-models\downloads\ollama-models"
MODEL_NAME = "granite"
CORPUS = r"D:\!Projects\benchmark-models\corpus\pg2600_slice.txt"
RESULT = r"D:\!Projects\benchmark-models\scripts\d3_ollama_results.json"

def log(msg):
    print("[%s] %s" % (time.strftime("%H:%M:%S"), msg), flush=True)

def wait_port(port, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with socket.create_connection(("127.0.0.1", port), 2):
                return True
        except OSError:
            time.sleep(1)
    return False

def api(path, payload=None, timeout=3600):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def gen(prompt, num_ctx, num_predict=128, temp=0.2):
    t0 = time.time()
    resp = api("/api/generate", {
        "model": MODEL_NAME, "prompt": prompt, "stream": False,
        "options": {"num_ctx": num_ctx, "num_predict": num_predict,
                    "temperature": temp, "seed": 42},
        "keep_alive": -1}, timeout=3600)
    dt = time.time() - t0
    pe = resp.get("prompt_eval_count", 0)
    ped = resp.get("prompt_eval_duration", 0) or 1  # ns
    ec = resp.get("eval_count", 0)
    ed = resp.get("eval_duration", 0) or 1          # ns
    pp = pe * 1e9 / ped if ped else 0.0
    tg = ec * 1e9 / ed if ed else 0.0
    return {"pp_tps": round(pp, 1), "tg_tps": round(tg, 1),
            "pe": pe, "ec": ec, "wall_s": round(dt, 1),
            "done": resp.get("done"), "err": resp.get("error")}

def kill_port(port):
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % port in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    if pids:
        time.sleep(4)

def main():
    p = None
    try:
        log("kill_port 8110 (baseline временно останавливаем)")
        kill_port(8110)

        log("запуск ollama serve (OLLAMA_MODELS=%s)" % MODELS_DIR)
        env = dict(os.environ)
        env["OLLAMA_MODELS"] = MODELS_DIR
        env["OLLAMA_NUM_THREADS"] = "12"
        env["OLLAMA_HOST"] = "127.0.0.1:%d" % PORT
        env["CUDA_VISIBLE_DEVICES"] = "0"
        logf = open(r"D:\!Projects\benchmark-models\scripts\ollama_serve_d3.log", "w", encoding="utf-8")
        p = subprocess.Popen(["ollama", "serve"], stdout=logf, stderr=subprocess.STDOUT, env=env)
        log("ollama serve PID %d, ждём порт %d" % (p.pid, PORT))
        if not wait_port(PORT, 120):
            log("FATAL: ollama serve не поднялся за 120с")
            sys.exit(2)
        log("port %d готов" % PORT)
        time.sleep(2)

        mf = r"D:\!Projects\benchmark-models\scripts\Modelfile.d3"
        with open(mf, "w", encoding="utf-8") as f:
            f.write("FROM %s\n" % GGUF)
        log("ollama create %s" % MODEL_NAME)
        r = subprocess.run(["ollama", "create", MODEL_NAME, "-f", mf],
                           capture_output=True, text=True, timeout=1800, env=env)
        log("create rc=%d out=%s err=%s" % (r.returncode, r.stdout.strip()[-200:], r.stderr.strip()[-200:]))
        if r.returncode != 0:
            log("FATAL: create не удался")
            sys.exit(3)

        short_prompt = ("Перечислите пять крупнейших рек России по длине. Формат: список с цифрами. "
                        "Для каждой реки укажите длину в километрах.") * 12  # ~300 ток RU
        with open(CORPUS, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        long_prompt = text[:130000] + "\n\nQuestion: Who is the main character in the first chapter? Answer briefly."

        log("прогрев (короткий, d0, num_ctx 4096)")
        gen(short_prompt[:500], 4096, num_predict=16)

        results = {}
        log("замер d0 (num_ctx 4096, 2 прогона, 128 ток)")
        for i in range(2):
            results["d0_r%d" % i] = gen(short_prompt, 4096, num_predict=128)
            log("  d0 r%d: PP=%.1f TG=%.1f wall=%.1f done=%s" % (
                i, results["d0_r%d" % i]["pp_tps"], results["d0_r%d" % i]["tg_tps"],
                results["d0_r%d" % i]["wall_s"], results["d0_r%d" % i]["done"]))

        log("замер 32k (num_ctx 32768, промпт ~32k ток, 2 прогона, 64 ток)")
        for i in range(2):
            results["32k_r%d" % i] = gen(long_prompt, 32768, num_predict=64)
            log("  32k r%d: PP=%.1f TG=%.1f pe=%d ec=%d wall=%.1f done=%s err=%s" % (
                i, results["32k_r%d" % i]["pp_tps"], results["32k_r%d" % i]["tg_tps"],
                results["32k_r%d" % i]["pe"], results["32k_r%d" % i]["ec"],
                results["32k_r%d" % i]["wall_s"], results["32k_r%d" % i]["done"],
                results["32k_r%d" % i]["err"]))

        with open(RESULT, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        log("результаты: %s" % RESULT)
    finally:
        if p is not None:
            log("остановка ollama serve (PID %d)" % p.pid)
            subprocess.run(["taskkill", "/F", "/PID", str(p.pid)], capture_output=True)
            time.sleep(3)
        kill_port(PORT)
        log("DONE")

if __name__ == "__main__":
    main()
