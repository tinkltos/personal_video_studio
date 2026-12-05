# Motion Transfer / Character Replacement Pipeline — Research Report

**Project:** Local AI Video Studio  
**Hardware Target:** RTX 5070 12GB VRAM  
**Date:** December 2026  
**Status:** Research Phase — No Implementation Yet

---

## Executive Summary

The objective is to implement a **true Motion Transfer / Character Replacement** pipeline where:
- **Input:** Reference video (person performing action/dance) + Character reference image (from Characters library)
- **Output:** New video where the character replaces the original person, reproducing movements, choreography, timing, and poses

This is **NOT** ordinary Image-to-Video generation. It requires video-to-video character replacement with motion transfer.

After extensive research, **three viable model families** exist for RTX 5070 12GB:

| Rank | Model Family | Mode | VRAM (12GB) | ComfyUI Integration | License |
|------|-------------|------|-------------|---------------------|---------|
| 1 | **Wan 2.2 Animate (14B)** | Mix (Replace) / Move (Animate) | GGUF Q4_K_M ~12 GB + offload | Native (ComfyUI 0.46+ template) | Apache 2.0 |
| 2 | **SCAIL-2 (Wan 2.1 14B int8)** | Replacement / Animation | int8 16.7 GB → offload to sys RAM | Native (ComfyUI 0.43+ core nodes) | MIT |
| 3 | **MiniMax H3 + Viggle Remake LoRA** | Swap / Edit | GGUF Q4_K_M 14.3 GB + --reserve-vram 8 | Custom node pack required | MiniMax H3 Community License |

**Recommendation for RTX 5070 12GB:** **Wan 2.2 Animate (GGUF Q4_K_M)** — best balance of native ComfyUI support, Apache 2.0 license, and motion/identity fidelity. SCAIL-2 int8 is a close second (MIT license, no custom nodes). MiniMax H3 requires more custom nodes and has restrictive license.

---

## 1. Compatible Models — Detailed Analysis

### 1.1 Wan 2.2 Animate (Wan2.2-Animate-14B)

**Source:** Wan-AI/Wan2.2-Animate-14B (HuggingFace)  
**Release:** September 19, 2025  
**Architecture:** 14B MoE DiT, unified character animation & replacement  
**License:** Apache 2.0 (fully permissive, commercial use allowed)

#### Modes
| Mode | Description |
|------|-------------|
| **Mix (Replacement)** | Replace character in driving video with reference character, preserving original lighting, color tone, camera |
| **Move (Animation)** | Animate reference character to copy motion/expressions from driving video, new background from prompt |

#### Model Files (ComfyUI FP8 Repack)
| File | Folder | Size |
|------|--------|------|
| Wan2_2-Animate-14B_fp8_e4m3fn_scaled_KJ.safetensors | diffusion_models/ | 18.4 GB |
| umt5_xxl_fp8_e4m3fn_scaled.safetensors | text_encoders/ | 6.74 GB |
| clip_vision_h.safetensors | clip_vision/ | 1.26 GB |
| wan_2.1_vae.safetensors | vae/ | 254 MB |
| lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors | loras/ | 738 MB |
| **Total** | | **~27 GB** |

#### GGUF Quantizations (QuantStack) — For 12GB VRAM
| Quant | File Size | Est. VRAM | Feasibility on RTX 5070 12GB |
|-------|-----------|-----------|------------------------------|
| Q2_K | 6.5 GB | 7.7 GB | ⚠️ Quality loss, tight |
| Q3_K_M | 8.6 GB | 10.2 GB | ✅ **Viable** |
| **Q4_K_M** | **11.5 GB** | **13.4 GB** | ✅ **Recommended** (offload + --reserve-vram) |
| Q5_K_M | 13.0 GB | 15.1 GB | ❌ Too high |
| Q8_0 | 18.7 GB | 20+ GB | ❌ |

#### ComfyUI Integration
- **Native template:** "Wan2.2 Animate" in ComfyUI Template Library (0.46+)
- **Required custom nodes:**
  - ComfyUI-KJNodes
  - comfyui_controlnet_aux (DWPreprocessor for pose/face)
- **Core nodes used:** WanAnimateToVideo, WanVideoSampler, CLIPVisionEncode, LoadVideo, GetVideoComponents
- **Resolution constraint:** Width/height must be multiples of 16
- **Frame constraint:** Length = 4n+1 (e.g., 81 frames = 5s @ 16fps)

#### VRAM Feasibility on RTX 5070 12GB
- FP8 model (18.4 GB) **does not fit** natively
- GGUF Q4_K_M (11.5 GB) **fits with offloading** — ComfyUI dynamic weight offloading streams from system RAM
- **System RAM requirement:** 32 GB minimum, 64 GB recommended for longer clips
- Tested on RTX 5070 12GB: 832×480, 57 frames → ~10 min (Loomance, Oct 2026)
- Peak VRAM ~11.4 GB, shared GPU memory ~26 GB (system RAM overflow)

#### Identity & Motion Fidelity
- **Identity preservation:** Strong (CLIP Vision + reference image conditioning)
- **Body motion:** Spatially-aligned skeleton signals (DWPreprocessor)
- **Facial expressions:** Implicit facial features from source frames
- **Hand gestures:** Supported via whole-body pose estimation
- **Environment integration:** Relighting LoRA preserves lighting/color tone (Mix mode)

---

### 1.2 SCAIL-2 (Wan 2.1 14B based)

**Source:** zai-org/SCAIL-2 (HuggingFace)  
**Release:** June 2026 (ComfyUI integration June 9, 2026)  
**Architecture:** Wan 2.1 14B + SCAIL-2 LoRA + SAM 3.1 tracking  
**License:** MIT (fully permissive)

#### Modes
| Mode | Description |
|------|-------------|
| **Replacement** | Swap tracked person in video with reference character |
| **Animation** | Drive reference character with motion from driving video |

#### Model Files (int8_convrot variant for 12GB)
| File | Folder | Size |
|------|--------|------|
| wan2.1_14B_SCAIL_2_int8_convrot.safetensors | diffusion_models/ | 16.65 GB |
| wan2.1_SCAIL_2_DPO_lora_bf16.safetensors | loras/ | 1.23 GB |
| lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors | loras/ | 0.74 GB |
| umt5_xxl_fp8_e4m3fn_scaled.safetensors | text_encoders/ | 6.74 GB |
| Wan2_1_VAE_bf16.safetensors | vae/ | 0.25 GB |
| clip_vision_h.safetensors | clip_vision/ | 1.26 GB |
| sam3.1_multiplex_fp16.safetensors | checkpoints/ | 1.75 GB |
| **Total** | | **~28.6 GB** |

#### ComfyUI Integration
- **Native template:** "SCAIL-2 Character Replacement" in Template Library (ComfyUI 0.43+)
- **Custom nodes required:** **None** — core ComfyUI nodes only
- **Core nodes:** WanSCAILToVideo, SCAIL2ColoredMask, SAM3_VideoTrack, Start Loop / End Loop
- **Resolution:** Default 896×512 (short side 512 fits 12GB)
- **Frame constraint:** 81 frames per segment (4n+1), 5-frame overlap for chaining
- **Long video:** Manual segment chaining via Extend subgraph

#### VRAM Feasibility on RTX 5070 12GB
- int8 model (16.65 GB) **streams from system RAM** — ComfyUI offloads automatically
- **Tested on RTX 3060 12GB:** 9.4s clip @ 512×896 → 24 min (The_frizzy1)
- **System RAM:** 32 GB tested, 64 GB recommended for longer clips
- Peak VRAM under 12GB with offload; system RAM peaks ~23-50 GB

#### Identity & Motion Fidelity
- **Identity preservation:** Strong (CLIP Vision + DPO LoRA)
- **Body motion:** SAM 3.1 tracking + colored masks for precise segmentation
- **Facial expressions:** Preserved via reference image conditioning
- **Environment integration:** Color transfer (Reinhard Lab) between segments
- **Multi-person:** Supports up to 4 people, selectable by index (0=leftmost)

---

### 1.3 MiniMax H3 + Viggle Remake LoRA

**Source:** Viggle/Viggle-Remake (HuggingFace) + MiniMax-H3 base  
**Release:** November 2026  
**Architecture:** MiniMax H3 (Ref2VA) + rank-256 LoRA (swap/edit)  
**License:** MiniMax H3 Community License (restrictive: no US/EU/UK/Korea commercial use)

#### Modes
| Mode | Description |
|------|-------------|
| **Swap** | Replace people/characters, multiple at once |
| **Edit** | Change objects, background, weather, lighting |

#### Model Files (12GB GGUF variant)
| File | Folder | Size |
|------|--------|------|
| viggle_remake_swap-Q4_K_M.gguf | diffusion_models/ | 14.3 GB |
| viggle_remake_edit-Q4_K_M.gguf | diffusion_models/ | 14.3 GB |
| qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors | text_encoders/ | 15.7 GB |
| minimax_h3_video_vae_int8_convrot.safetensors | vae/ | 2.8 GB |
| minimax_h3_audio_vae_fp32.safetensors | vae/ | 0.6 GB |
| h3_character_swap_pro4500_1000.safetensors | loras/ | 0.2 GB |
| **Total** | | **~33 GB** |

#### ComfyUI Integration
- **Custom nodes required:**
  - ComfyUI-Viggle-Remake (official node pack)
  - ComfyUI-GGUF (for GGUF loading)
  - ComfyUI-KJNodes
  - ComfyUI-VideoHelperSuite
  - TARA-H3 (motion sync)
- **Core nodes:** MiniMaxH3ReferenceToVideo, MiniMaxH3VideoVAE, MiniMaxH3AudioVAE
- **Resolution:** 832×480 (0.4 MP) for 12GB
- **Frame constraint:** 17n+5 (e.g., 124 frames), max ~9.4s per segment
- **Audio:** Preserves original soundtrack

#### VRAM Feasibility on RTX 5070 12GB
- **GGUF Q4_K_M (14.3 GB) + --reserve-vram 8** — required for 12GB
- **Tested on RTX 3060 12GB:** 226 frames @ 832×480 → 7:32 sampling (The Local Lab AI)
- **System RAM:** 50+ GB peak (major bottleneck)
- int8 variant limited to 124 frames on 12GB

#### Limitations
- **License:** MiniMax H3 Community License — commercial use restricted in US/EU/UK/Korea
- **Prompt complexity:** Requires 6-section prompt format with pinned keyframes
- **Keyframe painting:** Manual or Qwen-assisted painting of 1-4 reference frames required
- **Face fidelity:** Wide shots lose face detail; needs FaceRefine pass

---

### 1.4 Other Models Considered (Not Recommended for 12GB)

| Model | Reason for Exclusion |
|-------|---------------------|
| **Wan Animate 2 (14B)** | Requires 24GB+ for fp8 at 720p; GGUF not yet mature for ComfyUI |
| **Viggle-Animate (original)** | Superseded by Viggle Remake; requires painted keyframes |
| **MoCha** | No ComfyUI integration; requires designation mask for first frame |
| **Body Double (SAM 3.1 + FLUX + SCAIL-2)** | Multi-stage pipeline; 50 GB VRAM for segments; complex assembly |
| **LTXV / HunyuanVideo** | No native character replacement; identity preservation weak |

---

## 2. Proposed Test Specification

| Parameter | Value |
|-----------|-------|
| Character reference image | 1 image (from Characters library, pad-to-fit 832×480) |
| Reference video | 1 video (continuous shot, 5s, 16fps) |
| Output duration | 5 seconds |
| Output FPS | 16 FPS |
| Output frames | 81 frames (4n+1) |
| Target resolution | 832×480 |
| Shot type | Single continuous shot |
| Mode | **Replacement (Mix)** — character replaces person in reference video |

**Success Criteria:**
- Character identity visually matches reference image
- Body motion/choreography matches reference video
- Facial expressions transfer from reference video
- Hand gestures transfer
- Original lighting/color tone preserved (Mix mode)
- No major artifacts (flickering, morphing, identity drift)
- Generation completes within 30 minutes on RTX 5070 12GB

---

## 3. Proposed Architecture

### 3.1 Pipeline Overview

```
Reference Video (input)
    │
    ▼
┌─────────────────────────────────────┐
│ Video Preprocessing                 │
│ • LoadVideo → GetVideoComponents    │
│ • Extract frames, fps, audio        │
│ • Resize/pad to 832×480 if needed   │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│ Motion / Pose Extraction            │
│ • DWPreprocessor (comfyui_controlnet_aux)  │
│   - Whole-body pose (DWPose)        │
│   - Face keypoints                  │
│   - Hand keypoints                  │
│ • Output: pose_video (IMAGE batch)  │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│ Character Identity Conditioning     │
│ • LoadImage (character reference)   │
│ • CLIPVisionEncode                  │
│ • Pad-to-fit to 832×480 (existing)  │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│ Compatible Generation Model         │
│ • WanAnimateToVideo (Mix mode)      │
│   - reference_image: character      │
│   - pose_video: extracted motion    │
│   - positive/negative prompts       │
│   - width/height/length/batch_size  │
│   - clip_vision_output: identity    │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│ Video Decode & Output               │
│ • VAEDecodeTiled                    │
│ • CreateVideo (fps=16)              │
│ • SaveVideo                         │
│ • Optional: Re-attach original audio│
└─────────────────────────────────────┘
    │
    ▼
Output Video (832×480, 81 frames, 16fps)
```

### 3.2 Integration with Existing Architecture

**DO NOT BREAK existing WAN 2.2 TI2V-5B pipeline.**

- New workflow: `wan22_animate_mix` (separate builder module)
- New workflow type: `motion_transfer` in GenerationConfig
- Reuse existing:
  - `media_processor.prepare_reference_for_conditioning()` (pad-to-fit)
  - `comfyui_adapter` (upload, submit, wait)
  - Database models (Project, Character, ReferenceVideo, GenerationJob)
  - GenerationConfig contract (extend with motion_transfer fields)

### 3.3 New Database Fields (GenerationJob)

```sql
-- Add to generation_jobs table
motion_reference_video_id INTEGER REFERENCES reference_videos(id)
motion_transfer_mode TEXT CHECK (motion_transfer_mode IN ('replace', 'animate'))
pose_extraction_settings JSON  -- DWPreprocessor params
character_reference_image_id INTEGER REFERENCES character_references(id)
```

---

## 4. Required ComfyUI Nodes & Dependencies

### For Wan 2.2 Animate (Recommended)

| Component | Source | Install Method |
|-----------|--------|----------------|
| ComfyUI Core | Comfy-Org/ComfyUI | `git pull` to 0.46+ |
| WanAnimateToVideo | Built-in (ComfyUI 0.46+) | Native |
| WanVideoSampler | Built-in | Native |
| ComfyUI-KJNodes | KJNodes | ComfyUI Manager → Install |
| comfyui_controlnet_aux | Fannovel16 | ComfyUI Manager → Install |
| DWPreprocessor | Included in controlnet_aux | Auto |
| CLIPVisionLoader/Encode | Built-in | Native |

### Model Downloads (GGUF Q4_K_M for 12GB)

```bash
# Diffusion model (QuantStack GGUF)
huggingface-cli download QuantStack/Wan2.2-Animate-14B-GGUF \
  --include "*Q4_K_M*" --local-dir ./models/diffusion_models

# Text encoder (FP8 - shared with TI2V)
huggingface-cli download Comfy-Org/Wan_2.2_Repackaged \
  --include "text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" \
  --local-dir ./models

# CLIP Vision
huggingface-cli download Comfy-Org/Wan_2.2_Repackaged \
  --include "clip_vision/clip_vision_h.safetensors" \
  --local-dir ./models

# VAE
huggingface-cli download Comfy-Org/Wan_2.2_Repackaged \
  --include "vae/wan_2.1_vae.safetensors" \
  --local-dir ./models

# LightX2V LoRA (4-step distillation)
huggingface-cli download Kijai/WanVideo_lightx2v \
  --include "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors" \
  --local-dir ./models/loras
```

**Total download:** ~27 GB (FP8) or ~19 GB (GGUF Q4_K_M + FP8 encoders)

---

## 5. VRAM Feasibility Assessment

### RTX 5070 12GB — Wan 2.2 Animate GGUF Q4_K_M

| Stage | VRAM Usage | System RAM | Notes |
|-------|------------|------------|-------|
| Text Encoding (UMT5) | ~6.7 GB | — | Freed after encoding |
| CLIP Vision Encode | ~1.3 GB | — | Freed after encoding |
| Model Loading (streaming) | ~11.5 GB (peak) | ~26 GB | Dynamic offload |
| VAE Decode (tiled) | ~2-3 GB | — | Tile size 512 |
| **Peak Concurrent** | **~11.5 GB** | **~30-50 GB** | Within 12GB with offload |

**Verdict:** ✅ **Feasible** with:
- ComfyUI dynamic weight offloading (default on NVIDIA)
- `--reserve-vram 2` or default (let ComfyUI manage)
- System RAM ≥ 32 GB (64 GB recommended)
- Tile-based VAE decode (already used in TI2V pipeline)

### Comparison: Generation Time Estimates (832×480, 81 frames)

| Model | Steps | Est. Time (RTX 5070) | Notes |
|-------|-------|---------------------|-------|
| Wan 2.2 Animate (GGUF Q4_K_M) | 20 | ~15-20 min | With LightX2V LoRA: 4-8 steps → ~5-8 min |
| SCAIL-2 (int8) | 6 (turbo) | ~20-25 min | Per 81-frame segment |
| MiniMax H3 (GGUF Q4_K_M) | 8 (turbo) | ~7-10 min | Per 124-frame segment |

---

## 6. Exact Input/Output Requirements

### Inputs (from User/UI)
| Input | Type | Source | Validation |
|-------|------|--------|------------|
| Character reference image | IMAGE | Characters library (CharacterReference) | Pad-to-fit 832×480, single subject |
| Reference video | VIDEO | ReferenceVideo (project-scoped) | Continuous shot, 16fps target, ≥5s |
| Positive prompt | TEXT | User input (Scene description) | Required |
| Negative prompt | TEXT | Optional (system default) | Optional |
| Seed | INT | Optional (randomize default) | -1 = random |
| Steps | INT | 20 (or 4-8 with LightX2V) | 1-10000 |
| CFG | FLOAT | 5.0 | 0-100 |
| Shift | FLOAT | 8.0 (WAN 2.2) | 0-100 |

### Outputs
| Output | Type | Destination |
|--------|------|-------------|
| Generated video | VIDEO (MP4) | MediaAsset + Media Gallery |
| Generation snapshot | JSON | Database (new GenerationSnapshot table) |
| Workflow JSON | JSON | Database (linked to GenerationJob) |
| Preprocessing artifacts | JSON/VIDEO | Logs/debug (pose_video, masks) |

---

## 7. Implementation Plan (Minimal)

### Phase 1: Backend — Workflow Builder
- **File:** `src/local_ai_video_studio/workflows/wan22_animate.py`
- **Functions:**
  - `build_wan22_animate_mix_workflow()` — Replacement mode
  - `build_wan22_animate_move_workflow()` — Animation mode
  - `validate_wan22_animate_workflow()`
  - `describe_wan22_animate_workflow()`

### Phase 2: Backend — API & Job Processing
- **Route:** `POST /projects/{id}/motion-transfer-generations`
- **Worker:** Extend `generation_worker.py` for new workflow type
- **Config:** Extend `GenerationConfig` with `motion_transfer_mode`, `reference_video_id`

### Phase 3: Database — Generation Snapshots (Requirement 5)
- **New tables:** `GenerationSnapshot`, `GenerationSnapshotAsset`
- **Fields:** Model info, settings, source info, workflow JSON, execution info, report
- **Link:** `GenerationJob.snapshot_id → GenerationSnapshot.id`

### Phase 4: Frontend — UI
- **Page:** Motion Transfer configuration (similar to Configuration page)
- **Inputs:** Character selector, Reference video selector, Prompt, Advanced settings
- **Generation Inspector:** New tab in Media Gallery (Requirement 5B)

### Phase 5: Testing
- **Unit tests:** Workflow builder, validation, config resolution
- **Integration test:** End-to-end with test assets (5s clip)
- **Visual QA:** Compare output vs reference video motion

---

## 8. Minimal Test Plan

| Test ID | Description | Expected Result |
|---------|-------------|-----------------|
| MT-001 | Build WanAnimate Mix workflow with valid inputs | Valid workflow JSON, no validation errors |
| MT-002 | Workflow validation catches missing pose_video | Validation error |
| MT-003 | Workflow validation catches missing reference_image | Validation error |
| MT-004 | DWPreprocessor extracts pose from test video | Pose video frames generated |
| MT-005 | End-to-end generation (832×480, 81 frames, 20 steps) | Video generated, <30 min, no OOM |
| MT-006 | Identity preservation: character matches reference | Visual match ≥ 80% (subjective) |
| MT-007 | Motion transfer: body poses match reference video | Pose similarity ≥ 75% (DWPose comparison) |
| MT-008 | Face expression transfer | Expressions visible, no melting |
| MT-009 | Hand gesture transfer | Hands follow reference motion |
| MT-010 | Lighting/color preservation (Mix mode) | Background tone matches reference video |
| MT-011 | Generation snapshot created with all required fields | Snapshot in DB, all tabs populated |
| MT-012 | Reuse Configuration loads exact historical settings | New job with identical params (except seed) |

---

## 9. Generation Transparency & Configuration History (Requirement 5)

### 9.1 Automatic Generation Snapshot — Data Model

```python
# New SQLAlchemy models
class GenerationSnapshot(Base):
    __tablename__ = "generation_snapshots"
    id = Column(Integer, primary_key=True)
    generation_job_id = Column(Integer, ForeignKey("generation_jobs.id"), unique=True)
    
    # Model Information
    model_name = Column(String(255))
    model_version = Column(String(100))
    model_architecture = Column(String(100))
    model_file_names = Column(JSON)  # List of filenames
    model_hashes = Column(JSON)      # SHA256 when feasible
    vae_version = Column(String(100))
    text_encoder_version = Column(String(100))
    custom_nodes = Column(JSON)      # Node pack names + versions
    
    # Generation Settings (all actual values after normalization)
    resolution = Column(String(50))
    fps = Column(Float)
    frame_count = Column(Integer)
    duration_seconds = Column(Float)
    steps = Column(Integer)
    cfg = Column(Float)
    sampler = Column(String(50))
    scheduler = Column(String(50))
    shift = Column(Float)
    seed = Column(Integer)
    model_specific_params = Column(JSON)
    precision = Column(String(50))
    
    # Source Information
    character_id = Column(Integer, ForeignKey("characters.id"))
    character_reference_image_id = Column(Integer, ForeignKey("character_references.id"))
    motion_reference_video_id = Column(Integer, ForeignKey("reference_videos.id"))
    motion_video_properties = Column(JSON)  # width, height, fps, duration, frames
    preprocessing_settings = Column(JSON)   # pad-to-fit, pose extraction params
    pose_data_references = Column(JSON)     # Paths to extracted pose data
    
    # Workflow Information
    workflow_json = Column(JSON)            # Complete ComfyUI API workflow
    workflow_version = Column(String(50))
    workflow_node_config = Column(JSON)
    actual_input_values = Column(JSON)      # Post-normalization values
    
    # Execution Information
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    duration_seconds = Column(Float)
    gpu_model = Column(String(100))
    vram_peak_mb = Column(Integer)
    vram_avg_mb = Column(Integer)
    preprocessing_duration_seconds = Column(Float)
    inference_duration_seconds = Column(Float)
    errors_warnings = Column(JSON)
    
    # Generated Report
    generation_report = Column(Text)
    
    created_at = Column(DateTime, default=datetime.utcnow)
```

### 9.2 Generation Inspector UI — Tabs

| Tab | Content |
|-----|---------|
| **Overview** | Generation summary, source assets (thumbnails + links), status, duration |
| **Settings** | All generation parameters (resolved values, not defaults) |
| **Model & Workflow** | Model versions, dependencies, complete workflow JSON (view/download) |
| **Processing** | Preprocessing stages, motion extraction logs, generation stages |
| **Logs** | Technical logs, warnings, errors, ComfyUI output |
| **Report** | Auto-generated human-readable explanation |

### 9.3 Automatic Generation Report Template

```
# Generation Report — {generation_job_id}

## Model
- **Model:** {model_name} v{model_version} ({model_architecture})
- **Files:** {model_file_names}
- **VAE:** {vae_version} | **Text Encoder:** {text_encoder_version}
- **Custom Nodes:** {custom_nodes}
- **Precision:** {precision}

## Generation Settings
- **Resolution:** {width}×{height} @ {fps}fps | **Frames:** {frame_count} ({duration}s)
- **Steps:** {steps} | **CFG:** {cfg} | **Sampler:** {sampler} ({scheduler})
- **Shift:** {shift} | **Seed:** {seed} | **Precision:** {precision}
- **Model-specific:** {model_specific_params}

## Source Assets
- **Character:** {character_name} (ID: {character_id})
- **Reference Image:** {character_reference_image_id} (pad-to-fit: {preprocessing})
- **Motion Reference Video:** {motion_reference_video_id} ({video_props})
- **Pose Extraction:** {pose_extraction_settings}

## Workflow
- **Workflow Version:** {workflow_version}
- **Nodes:** {node_count} | **Key Nodes:** {key_node_types}
- **Complete Workflow:** [Download JSON]

## Execution
- **Started:** {started_at} | **Completed:** {completed_at} | **Duration:** {duration}s
- **GPU:** {gpu_model} | **Peak VRAM:** {vram_peak_mb} MB
- **Preprocessing:** {preprocessing_duration}s | **Inference:** {inference_duration}s
- **Errors/Warnings:** {errors_warnings}

## What Actually Happened
- Character reference processed: {describe_preprocessing}
- Motion extracted from reference video: {describe_pose_extraction}
- Character identity conditioned via: {describe_identity_conditioning}
- Workflow executed: {describe_workflow_execution}
- Limitations/compromises: {limitations}
- Inputs ignored/failed: {ignored_inputs}
```

### 9.4 Persistence & Reproducibility

- Snapshots stored in DB, linked to GenerationJob
- Workflow JSON and reports stored as persistent artifacts (BLOB/TEXT)
- Historical snapshots **never overwritten** by config changes
- "Reuse Configuration" action:
  - Loads saved `actual_input_values` as starting point
  - Warns if model version, dependencies, or source assets unavailable
  - Never silently substitutes different model/workflow

### 9.5 Verification Tests (Requirement 5G)

| Test | Description |
|------|-------------|
| SS-001 | Every generation creates a snapshot record |
| SS-002 | Saved `actual_input_values` match ComfyUI submitted parameters |
| SS-003 | Workflow JSON preserved exactly as submitted |
| SS-004 | Source assets correctly linked (character, reference video, pose data) |
| SS-005 | Failed generations retain diagnostic info (errors, partial workflow) |
| SS-006 | Historical snapshots unchanged after global config updates |
| SS-007 | Reuse Configuration loads correct historical settings |
| SS-008 | Generation Inspector displays all 6 tabs with correct data |

---

## 10. Recommendation Summary

| Decision | Recommendation |
|----------|----------------|
| **Primary Model** | Wan 2.2 Animate (GGUF Q4_K_M) |
| **Fallback Model** | SCAIL-2 int8 (if Wan Animate fails) |
| **VRAM Strategy** | ComfyUI dynamic offload + tiled VAE decode |
| **System RAM** | 64 GB recommended |
| **ComfyUI Version** | 0.46+ (native WanAnimateToVideo) |
| **Custom Nodes** | ComfyUI-KJNodes, comfyui_controlnet_aux |
| **License** | Apache 2.0 (Wan Animate) / MIT (SCAIL-2) |
| **Generation Time** | ~15-20 min (20 steps) or ~5-8 min (LightX2V 4-8 steps) |
| **Integration** | Separate workflow builder, shared snapshot system |

---

## 11. Next Steps

1. **User Review** — Confirm model choice and test parameters
2. **Model Download** — Fetch GGUF Q4_K_M + encoders to ComfyUI models dir
3. **ComfyUI Update** — Ensure 0.46+ with WanAnimateToVideo node
4. **Custom Nodes** — Install KJNodes + controlnet_aux via Manager
5. **Implementation Phase 1** — Workflow builder module
6. **Implementation Phase 2** — API, worker, database extensions
7. **Implementation Phase 3** — Generation Snapshot system (shared)
8. **Implementation Phase 4** — Frontend UI + Generation Inspector
9. **Testing** — Run minimal test plan (MT-001 to MT-012, SS-001 to SS-008)

---

## Appendix: Key References

- [Wan Animate 2: Motion Transfer — ComfyUI Docs](https://docs.comfy.org/tutorials/video/wan/wan-animate-2)
- [Wan2.2 Animate ComfyUI Native Workflow](https://docs.comfy.org/tutorials/video/wan/wan2-2-animate)
- [WanAnimate2ToVideo Node Documentation](https://docs.comfy.org/built-in-nodes/WanAnimate2ToVideo)
- [SCAIL-2 in ComfyUI](https://docs.comfy.org/tutorials/video/zai/scail2)
- [Viggle Remake COMFYUI.md](https://huggingface.co/Viggle/Viggle-Remake/blob/main/COMFYUI.md)
- [QuantStack Wan2.2-Animate-14B-GGUF](https://ggufmodels.com/model/wan2-2-animate-14b-by-quantstack)
- [The_frizzy1 SCAIL-2 12GB Workflow](https://github.com/Thefrizzy1/The_frizzy1-Workflows/tree/main/workflows/scail/scail2-character-swap-12gb)
- [The_frizzy1 MiniMax H3 12GB Workflow](https://github.com/Thefrizzy1/The_frizzy1-Workflows/tree/main/workflows/minimax/h3-character-swap-12gb)
- [Wan 2.2 on RTX 5070 12GB — Real Render Times](https://loomance.app/blog/animate-image-locally-wan-2-2-12gb-gpu)