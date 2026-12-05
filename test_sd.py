import asyncio
import httpx
import json

async def test_sd():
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

async def main():
    async with httpx.AsyncClient(base_url='http://192.168.0.108:8188', timeout=60) as client:
        await test_sd()

asyncio.run(main())