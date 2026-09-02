#!/bin/bash
# QA battery: N queries against :8110, log latency + answer snippet
BASE=http://127.0.0.1:8110/v1/chat/completions
OUT=RESULTS/qa_battery_$(date +%H%M).md
{
echo "# QA battery $(date '+%F %T') — model on :8110"
echo
}
run_q() {
  local name="$1"; local q="$2"; local maxtok="$3"
  local t0=$(date +%s.%N)
  local resp=$(curl -s -m 300 $BASE -H 'Content-Type: application/json' \
    -d "{\"model\":\"local\",\"max_tokens\":$maxtok,\"messages\":[{\"role\":\"user\",\"content\":$(python -c 'import json,sys;print(json.dumps(sys.argv[1]))' "$q")}]}")
  local t1=$(date +%s.%N)
  local content=$(printf '%s' "$resp" | python -c 'import json,sys;d=json.load(sys.stdin);m=d["choices"][0]["message"];u=d.get("usage",{});print(m.get("content","")[:400].replace("\n"," "),"||tokens:",u.get("completion_tokens"))')
  printf '## %s (%.1fs)\n%s\n\n' "$name" "$(echo "$t1 $t0" | awk '{print $1-$2}')" "$content"
}
{
run_q "RU math" "У Кости было 4 ряда по 6 яблок. Он съел 7 яблок, потом купил ещё в 3 раза больше, чем съел. Сколько теперь яблок у Кости?" 200
run_q "Tool-call intent" "Ты агент с инструментом get_weather(city). Пользователь: «Какая погода в Казани?». Ответь строго JSON: {\"tool\":\"...\",\"args\":{...}}" 100
run_q "RU QA" "Кто написал «Мастера и Маргариты» и в каком году роман впервые издан полностью?" 150
run_q "JSON extract" "Из текста «Иван Петров, 34 года, Москва» сделай JSON {name, age, city}. Только JSON." 80
run_q "Coherence long-ish" "Объясни в 5 предложениях, почему контекстное окно влияет на скорость генерации токенов в LLM." 250
echo "- done $(date '+%T')"
} >> "$OUT"
cat "$OUT"
