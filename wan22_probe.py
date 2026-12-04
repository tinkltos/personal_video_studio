"""Live diagnostic probe for the corrected Wan 2.2 TI2V pipeline.

Builds the workflow with the *production* builder (not a re-implementation),
prepares a real character reference with pad-to-fit, uploads it, submits it to
the running ComfyUI, records VRAM before/during/after and reports where the
result landed.

Usage:
    python3 wan22_probe.py smoke                 # 5 frames, text-to-video
    python3 wan22_probe.py ref                   # 5 frames + prepared reference
    python3 wan22_probe.py ref --length 81       # 81 frames + reference
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = os.environ.get("COMFYUI_URL", "http://192.168.0.108:8188").rstrip("/")
REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "src"))

# Probe output is a local artefact, not part of the repo; default to a
# directory beside the project so it survives on machines without /tmp.
DEFAULT_OUT_DIR = REPO / "probe_output"

# Portrait references used by the earlier QA jobs: 1166x1349 -> 832x480 keeps
# only 49.9% of its height under ComfyUI's centre-crop, which is the defect
# this probe was written to demonstrate.
REF_CANDIDATES = [
    REPO
    / "media/uploads/characters/f11fde30-ef52-4a56-81f7-fac296ab4764_Upbeat Living Room Dance.png",
    REPO
    / "media/uploads/characters/52084058-f26c-40db-87b7-9f05eb96a989_qa_char_ref_2.jpg",
]


def http(method, path, payload=None, timeout=120):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:500]
    except Exception as e:
        return None, str(e)


def upload(path: Path):
    boundary = "----probe" + str(int(time.time() * 1000))
    body = bytearray()
    body += f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{path.name}"\r\n'.encode()
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    body += f"Content-Type: {mime}\r\n\r\n".encode()
    body += path.read_bytes()
    body += f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        BASE + "/upload/image", data=bytes(body), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def vram():
    st, d = http("GET", "/system_stats")
    if st != 200 or not isinstance(d, dict):
        return None
    devs = d.get("devices")
    if isinstance(devs, list) and devs:
        v = devs[0]
        return {
            "total": round(v.get("vram_total", 0) / 1e9, 2),
            "free": round(v.get("vram_free", 0) / 1e9, 2),
        }
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=["smoke", "ref"],
                    help="smoke = text-to-video, ref = reference-conditioned")
    ap.add_argument("--length", type=int, default=5,
                    help="frames; must satisfy (L-1) %% 4 == 0 (default 5)")
    ap.add_argument("--width", type=int, default=832)
    ap.add_argument("--height", type=int, default=480)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--cfg", type=float, default=6.0)
    ap.add_argument("--seed", type=int, default=None,
                    help="omit for a random seed")
    ap.add_argument("--reference", type=Path, default=None,
                    help="override the reference image used in 'ref' mode")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR,
                    help="where the prepared reference is written "
                         "(default: %(default)s)")
    args = ap.parse_args()

    from local_ai_video_studio.workflows.wan22_ti2v import (
        DEFAULT_CFG,
        DEFAULT_STEPS,
        build_wan22_ti2v_workflow,
        validate_workflow,
    )

    length, width, height = args.length, args.width, args.height
    steps = args.steps or DEFAULT_STEPS
    cfg = args.cfg if args.cfg is not None else DEFAULT_CFG

    if (length - 1) % 4:
        print(f"FATAL: length={length} violates (L-1) % 4 == 0")
        return 2

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    start_image = None
    if args.mode == "ref":
        from local_ai_video_studio.media_processor import (
            prepare_reference_for_conditioning,
        )

        src = args.reference or next((p for p in REF_CANDIDATES if p.exists()), None)
        if not src or not Path(src).exists():
            print("FATAL: no reference image found; pass --reference PATH")
            return 2
        src = Path(src)
        print(f"reference: {src.name}  size={src.stat().st_size/1e6:.2f}MB")

        prep = prepare_reference_for_conditioning(
            source_path=src, out_dir=out_dir, width=width, height=height
        )
        prepared = Path(prep["path"])
        print(f"prepared : {prepared.name}")
        print(f"           original={prep['original_size']} padded={prep['padded']} "
              f"scale={prep['aspect_ratio_change']['scale_factor']:.4f} "
              f"panels={len(prep.get('panels_detected') or [])}")

        up = upload(prepared)
        start_image = up.get("name")
        print(f"uploaded : {start_image}  (subfolder={up.get('subfolder')!r} type={up.get('type')!r})")

    wf = build_wan22_ti2v_workflow(
        prompt="a cinematic medium shot of a woman dancing, natural motion, "
               "sharp detail, stable identity",
        negative_prompt="blurry, deformed, extra limbs, duplicate person, "
                       "watermark, low quality",
        width=width,
        height=height,
        length=length,
        steps=steps,
        cfg=cfg,
        seed=args.seed,
        start_image=start_image,
        filename_prefix=f"probe/{args.mode}_{int(time.time())}",
    )

    errors = validate_workflow(wf)
    print(f"\nworkflow : {len(wf)} nodes, validate_workflow -> {errors}")
    if errors:
        print("FATAL: refusing to submit an invalid workflow")
        return 2

    bad = [n.get("class_type") for n in wf.values()
           if n.get("class_type") in ("WanImageToVideo", "ImageBatch")]
    print(f"           Wan 2.1 nodes present: {bad or 'none'}")
    print(f"           latent start_image   : {wf['12']['inputs'].get('start_image')}")

    print(f"\nVRAM before: {vram()}")
    t0 = time.time()
    st, resp = http("POST", "/prompt", {"prompt": wf, "client_id": "wan22-probe"})
    print(f"submit     : HTTP {st} in {time.time()-t0:.2f}s")
    if st != 200 or not isinstance(resp, dict) or "prompt_id" not in resp:
        print(f"FATAL submit failed: {resp}")
        return 3

    pid = resp["prompt_id"]
    print(f"prompt_id  : {pid}")

    peak = vram()
    print(f"VRAM at t0 : {peak}")

    # Wait for *our* prompt to reach /history, not for the queue to look idle:
    # another client's job in flight (or a completed one drained from the
    # queue) would make "idle" true long before this run finished, and the
    # VRAM peak would then be measured too early.
    deadline = time.time() + max(300, length * 12)
    last = None
    while time.time() < deadline:
        st, d = http("GET", "/queue", timeout=30)
        if st == 200 and isinstance(d, dict):
            running = d.get("queue_running") or []
            pending = d.get("queue_pending") or []
            state = "running" if running else ("pending" if pending else "idle")
        else:
            state = "unknown"
        if state != last:
            print(f"  [{time.time()-t0:6.1f}s] queue: {state}")
            last = state

        cur = vram()
        if cur and (peak is None or cur["total"] - cur["free"] > peak["total"] - peak["free"]):
            peak = cur

        st, h = http("GET", f"/history/{pid}", timeout=30)
        if st == 200 and isinstance(h, dict) and pid in h:
            break
        time.sleep(3)
    else:
        print(f"FATAL: prompt {pid} never reached /history within "
              f"{max(300, length * 12)}s")
        return 4

    v = vram()
    if v:
        print(f"VRAM after : {v}")

    st, h = http("GET", f"/history/{pid}", timeout=30)
    status = "unknown"
    outputs = []
    if st == 200 and isinstance(h, dict) and pid in h:
        entry = h[pid]
        status = entry.get("status", {}).get("status_str", "unknown")
        for nid, out in (entry.get("outputs") or {}).items():
            for key in ("gifs", "videos", "images"):
                for item in out.get(key) or []:
                    outputs.append((nid, key, item.get("filename")))

    print(f"\n=== RESULT ===")
    print(f"status : {status}")
    print(f"peak   : {peak}")
    if outputs:
        for nid, key, fn in outputs:
            print(f"output : node {nid} {key} -> {fn}")
    else:
        print("output : none recorded in /history")

    return 0 if status == "success" else 1


if __name__ == "__main__":
    sys.exit(main())