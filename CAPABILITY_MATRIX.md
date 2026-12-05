# Frontend/Backend Capability Matrix

## Configuration Defaults by Mode

| Parameter | TI2V-5B (`wan22_ti2v`) | Move (`wan22_animate` + move) | Mix (`wan22_animate` + mix) |
|-----------|------------------------|-------------------------------|----------------------------|
| **Source** | `GenerationDefaults` base | `GenerationDefaults.for_mode(MOVE, 'wan22_animate')` | `GenerationDefaults.for_mode(MIX, 'wan22_animate')` |
| width | 832 | 832 | 832 |
| height | 480 | 480 | 480 |
| length | 49 (3s) | 81 (5s) | 81 (5s) |
| fps | 16 | 16 | 16 |
| **steps** | **20** | **4** (LightX2V) | **20** |
| **cfg** | **5.0** | **1.0** (LightX2V) | **5.0** |
| shift | 8.0 | 8.0 | 8.0 |
| sampler | uni_pc | uni_pc | uni_pc |
| scheduler | simple | simple | simple |
| randomize_seed | true | true | true |

## Frontend Settings Exposure

### MotionTransfer.tsx (Character Animation / Replacement)

| Setting | Exposed | Type | Default (Move) | Default (Mix) | Backend Equivalent |
|---------|---------|------|----------------|---------------|-------------------|
| Mode | ✅ Selector | move/mix | move | mix | `motion_transfer_mode` |
| Project | ✅ Dropdown | Project | - | - | `project_id` |
| Character | ✅ Grid | Character | - | - | `reference_image_id` (via char ref_photos[0]) |
| Reference Video | ✅ Grid | ReferenceVideo | - | - | `reference_video_id` |
| Prompt | ✅ TextArea | string | - | - | `prompt` |
| Negative Prompt | ✅ TextArea | string/null | null | null | `negative_prompt` |
| Resolution Preset | ✅ Select | 832x480/960x544/1280x704 | 832x480 | 832x480 | `resolution_preset` |
| Width | ✅ Number | int | 832 | 832 | `width` |
| Height | ✅ Number | int | 480 | 480 | `height` |
| Length (frames) | ✅ Number | int (4n+1) | 81 | 81 | `length` |
| FPS | ✅ Number | float | 16 | 16 | `fps` |
| Steps | ✅ Number | int | **4** | **20** | `steps` |
| CFG | ✅ Number | float | **1.0** | **5.0** | `cfg` |
| Seed | ✅ Text | string | random | random | `seed` |
| Shift | ✅ Number | float | 8.0 | 8.0 | `shift` |
| Sampler | ✅ Select | 7 options | uni_pc | uni_pc | `sampler_name` |
| Scheduler | ✅ Select | 7 options | simple | simple | `scheduler` |
| Randomize Seed | ✅ Checkbox | bool | true | true | `randomize_seed` |

### GenerationConfiguration.tsx (TI2V-5B)

| Setting | Exposed | Type | Default | Backend Equivalent |
|---------|---------|------|---------|-------------------|
| Project | ✅ Dropdown | Project | - | `project_id` |
| Scene | ✅ Dropdown | Scene | - | `scene_id` |
| Character | ✅ Grid | Character | - | `character_id` |
| Workflow | ✅ Select | string | wan22_ti2v | `workflow_id` |
| Prompt | ✅ TextArea | string | - | `prompt` |
| Negative Prompt | ✅ TextArea | string/null | null | `negative_prompt` |
| Resolution Preset | ✅ Select | 3 options | 832x480 | `resolution_preset` |
| Width | ✅ Number | int | 832 | `width` |
| Height | ✅ Number | int | 480 | `height` |
| Length | ✅ Number | int (4n+1) | 49 | `length` |
| FPS | ✅ Number | float | 16 | `fps` |
| Steps | ✅ Number | int | 20 | `steps` |
| CFG | ✅ Number | float | 5.0 | `cfg` |
| Seed | ✅ Text | string | random | `seed` |
| Shift | ⚠️ Accordion | float | 8.0 | `shift` |
| Sampler | ⚠️ Accordion | 7 options | uni_pc | `sampler_name` |
| Scheduler | ⚠️ Accordion | 7 options | simple | `scheduler` |
| Randomize Seed | ⚠️ Accordion | bool | true | `randomize_seed` |

## Missing / Mismatched Settings

### Backend Workflow Parameters (NOT exposed in frontend)

| Parameter | Move | Mix | Location | Notes |
|-----------|------|-----|----------|-------|
| `lora_lightx2v_strength` | ❌ | ❌ | `build_wan22_animate_workflow` | Default 1.0 |
| `lora_relight_strength` | N/A | ❌ | `build_wan22_animate_workflow` | Mix only, default 1.0 |
| `continue_motion_max_frames` | ❌ | ❌ | `build_wan22_animate_workflow` | Default 5, for chaining |
| `video_frame_offset` | ❌ | ❌ | `build_wan22_animate_workflow` | Default 0, for chaining |
| `pose_preprocess_resolution` | ❌ | ❌ | `build_wan22_animate_workflow` | Default 512 |
| `enable_face_preprocess` | ❌ | ❌ | `build_wan22_animate_workflow` | Default true |
| `enable_pose_preprocess` | ❌ | ❌ | `build_wan22_animate_workflow` | Default true |
| `sam2_model_name` | N/A | ❌ | `build_wan22_animate_workflow` | Default sam2_hiera_base_plus |
| `points_positive` | N/A | ❌ | `build_wan22_animate_workflow` | Manual PointsEditor input |
| `points_negative` | N/A | ❌ | `build_wan22_animate_workflow` | Manual PointsEditor input |
| `use_gguf` | ❌ | ❌ | `build_wan22_animate_workflow` | Default true (12GB VRAM) |

### Internal Workflow Parameters (Should NOT be user-facing)

| Parameter | Purpose |
|-----------|---------|
| `filename_prefix` | Output path, auto-generated per project |
| `reference_image` | ComfyUI filename, resolved from DB ID |
| `reference_video` | ComfyUI filename, assumes `references.mp4` |
| `mode` | Derived from `motion_transfer_mode` |

## Product Mode Definitions

### A. Character Animation (Move Mode)
- **Input**: Reference character image + Reference motion video
- **Output**: New video of character performing the motion
- **Scene**: NEW (generated from prompt)
- **Background**: Generated from prompt
- **Camera**: Generated from prompt
- **Status**: ✅ Validated working
- **Defaults**: steps=4, cfg=1.0, length=81 (LightX2V distillation)

### B. Character Replacement (Mix Mode)
- **Input**: Reference character image + Original footage video
- **Output**: Original footage with person replaced by character
- **Scene**: PRESERVED (original footage)
- **Background**: PRESERVED (original footage)
- **Camera**: PRESERVED (original footage)
- **Status**: ⚠️ Experimental - SAM2 tracking unstable, temporal flicker, no background reconstruction
- **Defaults**: steps=20, cfg=5.0, length=81

## Validation Rules

1. **Move mode requires**: `reference_video_id` + `reference_image_id`
2. **Mix mode requires**: `reference_video_id` + `reference_image_id` + character mask (SAM2)
3. **TI2V mode requires**: `character_id` (for reference images) OR text-only
4. **Length normalization**: All modes use 4n+1 frame format
5. **Resolution**: Wan2.2 Animate requires multiples of 16; TI2V requires multiples of 32
6. **Negative prompt semantics**: `None` = system default, `""` = explicit empty, `"text"` = custom

## Test Cases for Configuration Consistency

```python
# Test 1: Move mode defaults match validated config
config = GenerationConfigBase(
    prompt="test", project_id=1, workflow_id="wan22_animate",
    motion_transfer_mode=MotionTransferMode.MOVE,
    reference_video_id=1, reference_image_id=1
)
resolved = GenerationConfig.from_base(config)
assert resolved.steps == 4
assert resolved.cfg == 1.0
assert resolved.length == 81

# Test 2: Mix mode defaults
config = GenerationConfigBase(
    prompt="test", project_id=1, workflow_id="wan22_animate",
    motion_transfer_mode=MotionTransferMode.MIX,
    reference_video_id=1, reference_image_id=1
)
resolved = GenerationConfig.from_base(config)
assert resolved.steps == 20
assert resolved.cfg == 5.0
assert resolved.length == 81

# Test 3: TI2V defaults unchanged
config = GenerationConfigBase(
    prompt="test", project_id=1, workflow_id="wan22_ti2v"
)
resolved = GenerationConfig.from_base(config)
assert resolved.steps == 20
assert resolved.cfg == 5.0
assert resolved.length == 49

# Test 4: Explicit overrides respected
config = GenerationConfigBase(
    prompt="test", project_id=1, workflow_id="wan22_animate",
    motion_transfer_mode=MotionTransferMode.MOVE,
    reference_video_id=1, reference_image_id=1,
    steps=10, cfg=2.5
)
resolved = GenerationConfig.from_base(config)
assert resolved.steps == 10  # Override respected
assert resolved.cfg == 2.5   # Override respected

# Test 5: Frontend Move_DEFAULTS matches backend
# MOVE_DEFAULTS in MotionTransfer.tsx MUST equal GenerationDefaults.for_mode(MOVE, 'wan22_animate')
```