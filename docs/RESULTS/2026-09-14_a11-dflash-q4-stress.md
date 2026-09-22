# A11 DFlash n4 — Qwen3.6 UD-Q4_K_XL

Runtime `458681e`, CUDA 12.8, `--fit on --fit-ctx 262144`, `-np 1`, q4_0 KV, locked 2800 MHz.

## NIAH

- target=65536: actual=66710, pass=True, wall=137.62s, answer='Based on the telemetry record provided in the archive:\n\n*   **code**: CODE-65536\n*   **owner**: Ksenia\n*   **checksum**: 65850'
- target=131072: actual=133528, pass=True, wall=295.76s, answer='Based on the telemetry record provided in the archive:\n\n*   **code**: CODE-131072\n*   **owner**: Ksenia\n*   **checksum**: 131386'
- target=196608: actual=200337, pass=True, wall=478.55s, answer='Based on the telemetry record provided in the archive:\n\n*   **code**: CODE-196608\n*   **owner**: Ksenia\n*   **checksum**: 196922'
- target=245000: actual=249633, pass=True, wall=628.27s, answer='Based on the archive provided:\n\n*   **code**: CODE-245000\n*   **owner**: Ksenia\n*   **checksum**: 245314'

## HumanEval canonical subset
**5/10** passed.

- HumanEval/0: False IndentationError('unindent does not match any outer indentation level', ('<string>', 6, 17, '    return False\n', 6, -1))
- HumanEval/1: True 
- HumanEval/2: True 
- HumanEval/5: True 
- HumanEval/10: True 
- HumanEval/20: False SyntaxError("'(' was never closed", ('<string>', 26, 28, '            closest_pair = (sorted_numbers[i], sorted_numbers\n', 26, 0))
- HumanEval/30: False SyntaxError("'return' outside function", ('<string>', 2, 1, None, 2, 31))
- HumanEval/40: False SyntaxError("expected ':'", ('<string>', 36, 26, '            if total == 0\n', 36, 27))
- HumanEval/50: False SyntaxError("'return' outside function", ('<string>', 2, 1, None, 2, 78))
- HumanEval/100: True 

## Agentic stress
**2/3** passed.

- multi_param_tool: False 
- diff_patch: True 
- strict_json: True 

Артефакты: `D:\!Projects\benchmark-models\scripts\a11_dflash_q4_results.json`, `D:\!Projects\benchmark-models\scripts\a11_dflash_q4_server.log`, `a11_dflash_quant_stress.py`.
