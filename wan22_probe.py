"""Standalone probe: build a corrected Wan 2.2 TI2V-5B workflow and submit it.

Purpose: empirically verify the architecture fix (Wan22ImageToVideoLatent only,
no Wan 2.1-format WanImageToVideo conditioning) and the duration math before
touching application code.
"""
import json
import sys
import urllib.request

BASE = "http://192.168.0.108:8188"

# ---------------------------------------------------------------- validation
def build(prompt, width, height, length, fps, steps, cfg, shift, sampler,
          scheduler, negative, start_image, prefix, seed):
    nodes = {
        "1": {"class_type": "UNETLoader",
              "inputs": {"unet_name": "wan2.2_ti2v_5B_fp16.safetensors",
                         "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader",
              "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
                         "type": "wan", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "wan2.2_vae.safetensors"}},
        "4": {"class_type": "ModelSamplingSD3",
              "inputs": {"model": ["1", 0], "shift": shift}},
        "6": {"class_type": "CLIPTextEncode",
              "inputs": {"text": prompt, "clip": ["2", 0]}},
        "7": {"class_type": "CLIPTextEncode",
              "inputs": {"text": negative, "clip": ["2", 0]}},
        "10": {"class_type": "KSamplerAdvanced",
               "inputs": {"model": ["4", 0], "positive": ["6", 0], "negative": ["7", 0],
                          "latent_image": ["12", 0], "add_noise": "enable",
                          "noise_seed": seed, "steps": steps, "cfg": cfg,
                          "sampler_name": sampler, "scheduler": scheduler,
                          "start_at_step": 0, "end_at_step": 10000,
                          "return_with_leftover_noise": "disable"}},
        "12": {"class_type": "Wan22ImageToVideoLatent",
               "inputs": {"vae": ["3", 0], "width": width, "height": height,
                          "length": length, "batch_size": 1}},
        "20": {"class_type": "VAEDecode", "inputs": {"samples": ["10", 0], "vae": ["3", 0]}},
        "21": {"class_type": "CreateVideo", "inputs": {"images": ["20", 0], "fps": fps}},
        "22": {"class_type": "SaveVideo",
               "inputs": {"video": ["21", 0], "filename_prefix": prefix,
                          "format": "auto", "codec": "auto"}},
    }
    if start_image:
        nodes["5"] = {"class_type": "LoadImage", "inputs": {"image": start_image}}
        nodes["12"]["inputs"]["start_image"] = ["5", 0]
    return nodes


def post(path, payload):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    if mode == "smoke":
        # Cheap 5-frame smoke test purely to prove the graph executes.
        wf = build(
            prompt="a cat walking on a cobblestone street",
            width=320, height=192, length=5, fps=16, steps=2, cfg=5.0,
            shift=8.0, sampler="uni_pc", scheduler="simple",
            negative="blurry, low quality",
            start_image=None, prefix="video/probe_smoke", seed=12345,
        )
    else:
        wf = build(
            prompt="cinematic film still, young woman with long blonde hair in a "
                   "purple dress releasing a glowing sky lantern at dusk, warm lantern "
                   "light, floating lanterns in the sky, gentle wind, high detail",
            width=832, height=480, length=81, fps=16, steps=20, cfg=5.0,
            shift=8.0, sampler="uni_pc", scheduler="simple",
            negative="色调艳丽，过曝，静态，模糊，低分辨率，低质量，变形，畸形，残缺，多余肢体，"
                     "水印，字幕，文字，logo，噪点，最差质量",
            start_image="52084058-f26c-40db-87b7-9f05eb96a989_qa_char_ref_2.jpg",
            prefix="video/probe_full", seed=987654321,
        )
    print(json.dumps(wf, indent=1, ensure_ascii=False))
    res = post("/prompt", {"prompt": wf, "client_id": "probe"})
    print("SUBMIT:", json.dumps(res))
    print("PROMPT_ID:", res.get("prompt_id"))


if __name__ == "__main__":
    main()