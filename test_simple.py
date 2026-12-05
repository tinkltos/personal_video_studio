import asyncio
import httpx
import json

async def test():
    async with httpx.AsyncClient(base_url='http://192.168.0.108:8188', timeout=60) as client:
        # Test simple SD workflow
        workflow = {
            '1': {'class_type': 'CheckpointLoaderSimple', 'inputs': {'ckpt_name': 'v1-5-pruned-emaonly.safetensors'}},
            '2': {'class_type': 'CLIPTextEncode', 'inputs': {'text': 'a beautiful woman', 'clip': ['1', 1]}},
            '3': {'class_type': 'CLIPTextEncode', 'inputs': {'text': 'blurry, low quality', 'clip': ['1', 1]}},
            '4': {'class_type': 'EmptyLatentImage', 'inputs': {'width': 512, 'height': 512, 'batch_size': 1}},
            '5': {'class_type': 'KSampler', 'inputs': {'seed': 42, 'steps': 20, 'cfg': 7, 'sampler_name': 'euler', 'scheduler': 'normal', 'denoise': 1, 'model': ['1', 0], 'positive': ['2', 0], 'negative': ['3', 0], 'latent_image': ['4', 0]}},
            '6': {'class_type': 'VAEDecode', 'inputs': {'samples': ['5', 0], 'vae': ['1', 2]}},
            '7': {'class_type': 'SaveImage', 'inputs': {'images': ['6', 0], 'filename_prefix': 'test_simple'}},
        }
        
        r = await client.post('/prompt', json={'prompt': workflow, 'client_id': 'test_sd'})
        print(f'Submit: {r.status_code} - {r.text}')

async def test_wan():
    async with httpx.AsyncClient(base_url='http://192.168.0.108:8188', timeout=60) as client:
        # Upload reference image
        with open('/Users/taras/Documents/local-ai-video-studio/tetst_img.png', 'rb') as f:
            files = {'image': ('tetst_img.png', f, 'image/png')}
            r = await client.post('/upload/image', files=files)
            print(f'Image upload: {r.status_code}')
        
        # Test WanAnimateToVideo with correct connections
        workflow = {
            '1': {'class_type': 'UnetLoaderGGUF', 'inputs': {'unet_name': 'Wan2.2-Animate-14B-Q4_K_M.gguf', 'dequant_dtype': 'default', 'patch_dtype': 'default', 'patch_on_device': False, 'enable_fp16_accumulation': False, 'attention_override': 'none'}},
            '2': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': 'umt5_xxl_fp8_e4m3fn_scaled.safetensors', 'type': 'wan', 'device': 'default'}},
            '3': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'wan_2.1_vae.safetensors'}},
            '4': {'class_type': 'CLIPVisionLoader', 'inputs': {'clip_name': 'clip_vision_h.safetensors'}},
            '5': {'class_type': 'LoraLoaderModelOnly', 'inputs': {'model': ['1', 0], 'lora_name': 'lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors', 'strength_model': 1.0}},
            '6': {'class_type': 'ModelSamplingSD3', 'inputs': {'model': ['5', 0], 'shift': 8.0}},
            '7': {'class_type': 'CLIPTextEncode', 'inputs': {'text': 'A person dancing', 'clip': ['2', 0]}},
            '8': {'class_type': 'CLIPTextEncode', 'inputs': {'text': 'blurry, low quality', 'clip': ['2', 0]}},
            '9': {'class_type': 'LoadImage', 'inputs': {'image': 'tetst_img.png'}},
            '10': {'class_type': 'CLIPVisionEncode', 'inputs': {'clip_vision': ['4', 0], 'image': ['9', 0], 'crop': 'none'}},
            '11': {'class_type': 'LoadVideo', 'inputs': {'file': 'references.mp4'}},
            '12': {'class_type': 'GetVideoComponents', 'inputs': {'video': ['11', 0]}},
            '13': {'class_type': 'ImageScale', 'inputs': {'image': ['12', 0], 'upscale_method': 'lanczos', 'width': 512, 'height': 512, 'crop': 'center'}},
            '14': {'class_type': 'PixelPerfectResolution', 'inputs': {'original_image': ['12', 0]}, 'widgets_values': [512, 512, 'Just Resize']},
            '15': {'class_type': 'DWPreprocessor', 'inputs': {'image': ['13', 0], 'resolution': 512}, 'widgets_values': ['disable', 'enable', 'disable', 512, 'yolox_l.onnx', 'dw-ll_ucoco_384_bs5.torchscript.pt', 'disable']},
            '16': {'class_type': 'DWPreprocessor', 'inputs': {'image': ['13', 0], 'resolution': 512}, 'widgets_values': ['enable', 'enable', 'enable', 512, 'yolox_l.onnx', 'dw-ll_ucoco_384_bs5.torchscript.pt', 'disable']},
            '17': {'class_type': 'WanAnimateToVideo', 'inputs': {'positive': ['7', 0], 'negative': ['8', 0], 'vae': ['3', 0], 'width': 832, 'height': 480, 'length': 81, 'batch_size': 1, 'clip_vision_output': ['10', 0], 'reference_image': ['9', 0], 'face_video': ['16', 0], 'pose_video': ['15', 0], 'continue_motion_max_frames': 5, 'video_frame_offset': 0}},
            '18': {'class_type': 'KSamplerAdvanced', 'inputs': {'model': ['6', 0], 'positive': ['17', 0], 'negative': ['17', 1], 'latent_image': ['17', 2], 'add_noise': 'enable', 'noise_seed': 42, 'steps': 4, 'cfg': 1.0, 'sampler_name': 'uni_pc', 'scheduler': 'simple', 'start_at_step': 0, 'end_at_step': 10000, 'return_with_leftover_noise': 'disable', 'control_after_generate': 'randomize'}},
            '19': {'class_type': 'VAEDecodeTiled', 'inputs': {'samples': ['18', 0], 'vae': ['3', 0], 'tile_size': 512, 'overlap': 64, 'temporal_size': 64, 'temporal_overlap': 8}},
            '19': {'class_type': 'CreateVideo', 'inputs': {'images': ['18', 0], 'fps': 16, 'audio': ['11', 1]}},
            '19': {'class_type': 'SaveVideo', 'inputs': {'images': ['19', 0], 'filename_prefix': 'video/test_fix5', 'format': 'auto', 'codec': 'auto'}},
        }
        
        # Upload reference image
        with open('/Users/taras/Documents/local-ai-video-studio/tetst_img.png', 'rb') as f:
            files = {'image': ('tetst_img.png', f, 'image/png')}
            r = await client.post('/upload/image', files=files)
            print(f'Image upload: {r.status_code}')
        
        r = await client.post('/prompt', json={'prompt': workflow, 'client_id': 'test_final2'})
        print(f'Submit: {r.status_code} - {r.text}')

async def main():
    async with httpx.AsyncClient(base_url='http://192.168.0.108:8188', timeout=60) as client:
        await test_wan()

asyncio.run(main())