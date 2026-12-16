"""
Parallel Batch Orchestrator: Renders all 10 x 30-second (1080x1920, 30fps)
ScopeX CAD Roadmap TikTok videos using 4 concurrent FreeCAD worker processes.
"""
import os
import sys
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

FREECAD_PY = r"C:\Program Files\FreeCAD 1.1\bin\python.exe"
RENDER_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "render_episode.py")
MAX_WORKERS = 4

# Schedule heaviest Episode 10 first so it never becomes a straggler tail!
JOB_ORDER = [10, 1, 2, 3, 4, 5, 6, 7, 8, 9]


def run_one(ep):
    t0 = time.time()
    print(f">>> STARTING EPISODE {ep:02d}...", flush=True)
    proc = subprocess.run(
        [FREECAD_PY, "-u", RENDER_SCRIPT, "--ep", str(ep)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    dt = time.time() - t0
    if proc.returncode != 0:
        print(f"!!! EPISODE {ep:02d} FAILED ({dt:.1f}s) code={proc.returncode}\n{proc.stderr[-800:]}\n{proc.stdout[-800:]}", flush=True)
        return ep, False, dt
    done_lines = [ln for ln in proc.stdout.splitlines() if "[EP" in ln]
    tail = done_lines[-1] if done_lines else "OK"
    print(f"<<< FINISHED EPISODE {ep:02d} in {dt:.1f}s | {tail}", flush=True)
    return ep, True, dt


def main():
    t_all = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futs = {pool.submit(run_one, ep): ep for ep in JOB_ORDER}
        for fut in as_completed(futs):
            results.append(fut.result())

    results.sort(key=lambda x: x[0])
    ok_cnt = sum(1 for _, ok, _ in results if ok)
    print(f"\n================ SUMMARY: {ok_cnt}/10 SUCCEEDED in {time.time() - t_all:.1f}s ================", flush=True)
    for ep, ok, dt in results:
        print(f"  EP {ep:02d}: {'OK' if ok else 'FAILED'} ({dt:.1f}s)", flush=True)
    if ok_cnt < 10:
        sys.exit(1)


if __name__ == "__main__":
    main()
