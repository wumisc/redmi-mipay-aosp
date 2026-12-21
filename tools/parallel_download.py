#!/usr/bin/env python3
"""分段多线程下载大文件（带断点续传），用于小米固件包。"""
import os, sys, time, threading, urllib.request, concurrent.futures

def main():
    url, out = sys.argv[1], sys.argv[2]
    threads = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    chunk = 16 * 1024 * 1024
    os.makedirs(out + ".parts", exist_ok=True)

    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        size = int(r.headers["Content-Length"])
    print(f"total={size} bytes ({size/1e9:.2f} GB), threads={threads}", flush=True)

    ranges = []
    for i, s in enumerate(range(0, size, chunk)):
        ranges.append((i, s, min(s + chunk - 1, size - 1)))

    lock = threading.Lock()
    done = [0]
    t0 = time.time()

    def fetch(item):
        idx, s, e = item
        want = e - s + 1
        p = os.path.join(out + ".parts", f"{idx:05d}")
        if os.path.exists(p) and os.path.getsize(p) == want:
            with lock:
                done[0] += want
            return
        for attempt in range(6):
            try:
                rq = urllib.request.Request(url, headers={"Range": f"bytes={s}-{e}", "User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(rq, timeout=120) as r:
                    data = r.read()
                if len(data) != want:
                    raise IOError(f"short read {len(data)} != {want}")
                tmp = p + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, p)
                with lock:
                    done[0] += want
                return
            except Exception as ex:
                if attempt == 5:
                    raise
                time.sleep(2 + attempt * 2)

    def reporter():
        while True:
            time.sleep(10)
            with lock:
                d = done[0]
            sp = d / max(time.time() - t0, 1)
            print(f"{d/1e9:.2f}/{size/1e9:.2f} GB ({d/size*100:.1f}%) {sp/1e6:.2f} MB/s", flush=True)
            if d >= size:
                break

    threading.Thread(target=reporter, daemon=True).start()
    with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as ex:
        list(ex.map(fetch, ranges))

    print("assembling...", flush=True)
    with open(out, "wb") as fo:
        for idx, s, e in ranges:
            with open(os.path.join(out + ".parts", f"{idx:05d}"), "rb") as fi:
                fo.write(fi.read())
    print(f"done: {out} size={os.path.getsize(out)}", flush=True)

if __name__ == "__main__":
    main()