#!/usr/bin/env python3
"""只下载 payload.bin 中指定字节区间（通过 zip 的 HTTP Range），写入稀疏文件。
用法: fetch_payload_range.py URL OUT_PAYLOAD_BIN PAYLOAD_START PAYLOAD_END [threads] [chunk_mb]
"""
import os, sys, time, threading, urllib.request, concurrent.futures

URL = sys.argv[1]
OUT = sys.argv[2]
PS = int(sys.argv[3])
PE = int(sys.argv[4])
THREADS = int(sys.argv[5]) if len(sys.argv) > 5 else 12
CHUNK = (int(sys.argv[6]) if len(sys.argv) > 6 else 8) * 1024 * 1024
# payload.bin 在 zip 中的起始偏移（warsaw OS4.0.11 包实测为 4992）
ZIP_PAYLOAD_OFF = int(os.environ.get("ZIP_PAYLOAD_OFF", "4992"))

parts_dir = OUT + f".range_{PS}_{PE}.parts"
os.makedirs(parts_dir, exist_ok=True)

# 预分配稀疏文件
if not os.path.exists(OUT) or os.path.getsize(OUT) < PE:
    with open(OUT, "ab") as f:
        f.truncate(PE)

ranges = []
for i, s in enumerate(range(PS, PE, CHUNK)):
    ranges.append((i, s, min(s + CHUNK, PE + 1) - 1))

lock = threading.Lock(); done = [0]; t0 = time.time()

def fetch(item):
    idx, s, e = item
    want = e - s + 1
    p = os.path.join(parts_dir, f"{idx:05d}")
    if os.path.exists(p) and os.path.getsize(p) == want:
        with lock: done[0] += want
        return
    last = None
    for attempt in range(6):
        try:
            rq = urllib.request.Request(URL, headers={
                "Range": f"bytes={s + ZIP_PAYLOAD_OFF}-{e + ZIP_PAYLOAD_OFF}",
                "User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(rq, timeout=90) as r:
                data = r.read()
            if len(data) != want:
                raise IOError(f"short read {len(data)} != {want}")
            with open(p + ".tmp", "wb") as f:
                f.write(data)
            os.replace(p + ".tmp", p)
            with lock: done[0] += want
            return
        except Exception as ex:
            last = ex
            time.sleep(2 + attempt * 3)
    raise last

def reporter():
    while True:
        time.sleep(10)
        with lock: d = done[0]
        total = PE - PS + 1
        sp = d / max(time.time() - t0, 1)
        print(f"[range] {d/1e6:.0f}/{total/1e6:.0f} MB ({d/total*100:.1f}%) {sp/1e6:.2f} MB/s", flush=True)
        if d >= total: break

threading.Thread(target=reporter, daemon=True).start()
with concurrent.futures.ThreadPoolExecutor(max_workers=THREADS) as ex:
    list(ex.map(fetch, ranges))

print("writing sparse payload...", flush=True)
with open(OUT, "r+b") as fo:
    for idx, s, e in ranges:
        fo.seek(s)
        with open(os.path.join(parts_dir, f"{idx:05d}"), "rb") as fi:
            fo.write(fi.read())
print("done", flush=True)