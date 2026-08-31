# -*- coding: utf-8 -*-
"""D6 v2: A/B mmap vs --load-mode none с надёжными замерами (PowerShell Get-Process).
Ждём полной загрузки (health + стабилизация VRAM), затем снимаем PrivateMemory/WorkingSet.
"""
import json, os, subprocess, sys, time, urllib.request

SERVER = r"D:\!Projects\benchmark-models\src-llama\llama.cpp\build-cu12\bin\llama-server.exe"
MODEL = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf"
MMPROJ = r"D:/LMStudio/models/unsloth/Qwen3.6-35B-A3B-MTP-GGUF/mmproj-F32.gguf"
LOG_NONE = r"D:\!Projects\benchmark-models\downloads\d6_nommap_server.log"
LOG_BASE = r"D:\!Projects\benchmark-models\scripts\llama_restart_08xx.log"
PORT = 8110
BASE_ARGS = ["-m", MODEL, "--mmproj", MMPROJ, "--alias", "local", "-ngl", "999",
             "-c", "262144", "-ctk", "q8_0", "-ctv", "q8_0", "-fa", "on", "-t", "12",
             "-b", "2048", "-ub", "512",
             "--spec-type", "draft-mtp", "--spec-draft-n-min", "1", "--spec-draft-n-max", "3",
             "--chat-template-kwargs", '{"enable_thinking":false}',
             "--host", "127.0.0.1", "--port", "8110"]


def kill_port(port):
    out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore")
    pids = set()
    for line in out.splitlines():
        if ":%d " % port in line and "LISTENING" in line:
            pids.add(line.split()[-1])
    for pid in pids:
        subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
    if pids:
        time.sleep(6)


def health():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=4) as r:
            return r.status == 200
    except Exception:
        return False


def vram_mib():
    out = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                                   "--format=csv,noheader,nounits"], text=True)
    return float(out.strip().split(",")[0])


def ps_mem(pid):
    """(PrivateMemoryGB, WorkingSetGB) через PowerShell (надёжно для 64-бит)."""
    ps = ("$p=Get-Process -Id %d; '{0:0.00}|{1:0.00}' -f "
          "($p.PrivateMemorySize64/1GB), ($p.WorkingSet64/1GB)" % pid)
    out = subprocess.check_output(["powershell", "-NoProfile", "-Command", ps],
                                  text=True, errors="ignore")
    priv, ws = out.strip().split("|")
    return float(priv.replace(",", ".")), float(ws.replace(",", "."))


def wait_loaded(timeout=180):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if health():
            # стабилизация: VRAM не должна расти два замера подряд
            v1, v2 = vram_mib(), vram_mib()
            time.sleep(10)
            v2 = vram_mib()
            if v2 <= v1 + 50:
                return True
        time.sleep(5)
    return health()


def start(extra_args, logpath):
    kill_port(PORT)
    env = dict(os.environ)
    env["PATH"] = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin;" + env.get("PATH", "")
    args = [SERVER] + BASE_ARGS + extra_args
    logf = open(logpath, "w", encoding="utf-8")
    p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, env=env)
    ok = wait_loaded()
    print("  started pid=%d loaded=%s vram=%.0f" % (p.pid, ok, vram_mib()), flush=True)
    return p.pid, ok


def snapshot(tag, pid):
    priv, ws = ps_mem(pid)
    vram = vram_mib()
    print("  %s: priv=%.2f GB ws=%.2f GB vram=%.0f MiB" % (tag, priv, ws, vram), flush=True)
    return {"tag": tag, "pid": pid, "priv_gb": priv, "ws_gb": ws, "vram_mib": vram}


def main():
    res = []
    pid_mmap = int(sys.argv[1])
    print("STEP1 mmap (current): pid=%d" % pid_mmap, flush=True)
    res.append(snapshot("mmap", pid_mmap))

    print("STEP2 load-mode none: restart", flush=True)
    pid_none, ok = start(["--load-mode", "none"], LOG_NONE)
    if ok:
        time.sleep(5)
        res.append(snapshot("load-mode-none", pid_none))
    else:
        res.append({"tag": "load-mode-none", "error": "server not ready"})

    print("STEP3 restore baseline (mmap)", flush=True)
    pid_base, ok = start([], LOG_BASE)
    if ok:
        time.sleep(5)
        res.append(snapshot("restored-mmap", pid_base))
    else:
        res.append({"tag": "restored-mmap", "error": "server not ready"})

    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
