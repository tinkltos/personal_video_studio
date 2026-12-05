# WAN 2.2 TI2V-5B Builder Audit - Status

## Audit Status: COMPLETED

### Changes Made

#### 1. Reference Image Pipeline Fix
- **File**: `src/local_ai_video_studio/api/routes.py`
- **Fix**: Added check in `_build_generation_workflow()` and `trigger_comfyui_generation()`
- **Behavior**: If `character_id` is set but character has no reference images, raise `HTTP 400` error instead of silently degrading to T2V mode
- **Root cause fixed**: Task #55 previously had `character_id=null`, `reference_images=[]` due to silent T2V degradation

#### 2. Builder Diagnostics Fix
- **File**: `src/local_ai_video_studio/workflows/wan22_ti2v.py`
- **Fix**: `describe_workflow()` now separates `primary_image` from `reference_images`
- **Before**: Primary image hidden, only extra references shown
- **After**: `primary_image` = conditioning image wired to `start_image`, `reference_images` = extra reported but not connected

#### 3. Workflow Validation Fix
- **File**: `src/local_ai_video_studio/workflows/wan22_ti2v.py`
- **Fix**: `validate_workflow()` now accepts both string and integer output indices in ComfyUI `["node_id", output_index]` links
- **Bug fixed**: Previous `isinstance(part, str)` rejected valid ComfyUI links where output_index is an integer
- **Feature**: Now correctly detects dangling references

#### 4. Negative Prompt Semantics
- **Verified**: None = system default, "" = explicit empty, custom text = used as provided
- **File**: `src/local_ai_video_studio/workflows/wan22_ti2v.py` (no changes needed, already correct)

#### 5. Generation Parameters
- **Verified**: sampler, scheduler, shift, steps, CFG all correctly transmitted to ComfyUI
- **File**: `src/local_ai_video_studio/workflows/wan22_ti2v.py` (no changes needed, already correct)

#### 6. WebSocket Progress Tracking
- **File**: `src/local_ai_video_studio/api/routes.py`
- **Added**: `ConnectionManager` class, `/ws/progress/{job_id}` and `/ws/comfyui` endpoints
- **Purpose**: Real-time progress updates and ComfyUI event forwarding

### Test Results
- **All 110 tests pass**
- Verified: reference image pipeline, builder diagnostics, workflow validation, negative prompt semantics, generation parameters, mode selection

### Modified Files
- `src/local_ai_video_studio/api/routes.py` - 189 additions
- `src/local_ai_video_studio/workflows/wan22_ti2v.py` - 25 additions
- `AUDIT_REPORT.md` - new file (root cause analysis and documentation)

### Key Verification Results

| Scenario | Mode | Primary Image | Result |
|---|---|---|---|
| With reference image | I2V | wired to start_image | ✓ |
| Without reference image | T2V | none | ✓ |
| Character without references | Error | N/A | HTTP 400 raised ✓ |