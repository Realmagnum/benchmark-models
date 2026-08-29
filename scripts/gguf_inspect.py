#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Инспектор GGUF-заголовка: архитектура, вокабуляр, типы тензоров, MTP-слои.
Использование: python gguf_inspect.py <model.gguf> [--tensors N] [--mtp]
Работает и на частично скачанном файле (заголовок в начале).
Важно: счётчик метаданных = u64; enum типов у форков СВОЙ (TQ3_4S может быть 41/46/14).
"""
import struct, sys, collections

# Стандартные типы GGML (для сравнения; у форков id могут отличаться!)
GGML_TYPES = {
    0:"f32",1:"f16",2:"q4_0",3:"q4_1",6:"q5_0",7:"q5_1",8:"q8_0",
    9:"q8_1",10:"q2_k",11:"q3_k",12:"q4_k",13:"q5_k",14:"q6_k",15:"q8_k",
    16:"iq2_xxs",17:"iq2_xs",18:"iq3_xxs",19:"iq1_s",20:"iq4_nl",21:"iq3_s",
    22:"iq2_s",23:"iq4_xs",24:"i8",25:"i16",26:"i32",27:"i64",28:"f64",
    29:"iq1_m",30:"bf16",31:"q4_0_4_4",32:"q4_0_4_8",33:"q4_0_8_8",
    34:"tq1_0",35:"tq2_0",  # mainline
    41:"tq3_4s",46:"tq3_1s",47:"tq4_1s",  # TheTom/turbo-tan (примеры!)
}

def rd(fmt, f):
    return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]

def main():
    path = sys.argv[1]
    show_tensors = "--tensors" in sys.argv
    n_tensors_show = 40
    if "--tensors" in sys.argv:
        i = sys.argv.index("--tensors")
        if i+1 < len(sys.argv) and sys.argv[i+1].isdigit():
            n_tensors_show = int(sys.argv[i+1])
    only_mtp = "--mtp" in sys.argv

    with open(path, "rb") as f:
        magic = f.read(4)
        assert magic == b"GGUF", f"не GGUF: {magic}"
        ver = rd("<I", f)
        n_tensors = rd("<Q", f)
        n_kv = rd("<Q", f)   # u64! (баг-ловушка)
        print(f"GGUF v{ver} | тензоров: {n_tensors} | kv-меток: {n_kv}")

        arch = ""
        for _ in range(n_kv):
            klen = rd("<Q", f); key = f.read(klen).decode("utf-8", "replace")
            t = rd("<I", f)
            if t == 0: rd("<I", f)                    # f32
            elif t == 1: rd("<I", f)                  # f16
            elif t in (8, 24, 25, 26, 27): rd("<q", f)  # i8/i16/i32/i64/q8_0
            elif t == 30: f.read(2)                   # bf16
            elif t == 7: rd("<q", f)                  # bool
            elif t == 10:                              # array
                atype = rd("<I", f); alen = rd("<Q", f)
                if atype == 8: f.read(alen)
                elif atype == 0: f.read(4*alen)
                elif atype == 1: f.read(2*alen)
                elif atype == 6: f.read(alen)         # string array
                elif atype == 10:                      # nested arrays
                    for _ in range(alen): rd("<I", f); n2 = rd("<Q", f)
                    f.seek(-8, 1)
                else:
                    f.read(alen * 8)
            elif t == 2:                               # string
                slen = rd("<Q", f); val = f.read(slen).decode("utf-8", "replace")
                if key in ("general.architecture", "general.name", "tokenizer.ggml.model",
                           "general.file_type"):
                    print(f"  [{key}] = {val}")
                if key == "general.architecture": arch = val
            else:
                f.read(8)  # неизвестный скаляр — пропуск 8 байт

        print(f"Архитектура: {arch}")
        # Типы тензоров
        types = collections.Counter()
        mtp = []
        first = []
        for i in range(n_tensors):
            tlen = rd("<Q", f); name = f.read(tlen).decode("utf-8", "replace")
            typ = rd("<I", f); rd("<Q", f)  # n_dims
            n_dims = 0
            # на самом деле n_dims уже прочитан; читаем dims
            f.seek(-8, 1); n_dims = rd("<Q", f)
            dims = [rd("<Q", f) for _ in range(n_dims)]
            types[typ] += 1
            if "nextn" in name or ".mtp" in name.lower(): mtp.append((name, typ))
            if i < n_tensors_show: first.append((name, typ, dims))
        print(f"Типы тензоров (id: имя — кол-во):")
        for tid, cnt in types.most_common():
            print(f"  {tid:3d} {GGML_TYPES.get(tid, '??? (форк?)'):10s} × {cnt}")
        if mtp:
            print(f"MTP-слои ({len(mtp)}):")
            for n, t in mtp[:12]: print(f"  {n}  [{GGML_TYPES.get(t, t)}]")
        else:
            print("MTP-слоёв НЕ найдено (нет blk.*.nextn.*)")
        if show_tensors:
            print(f"Первые {n_tensors_show} тензоров:")
            for n, t, d in first: print(f"  {n}  {GGML_TYPES.get(t,t)}  dims={d}")

if __name__ == "__main__":
    main()
