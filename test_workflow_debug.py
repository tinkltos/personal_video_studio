#!/usr/bin/env python3
"""
Debug script to see what's being sent to ComfyUI
"""
import asyncio
import httpx
import json
from local_ai_video_studio.comfyui_adapter import ComfyUIAdapter

async def test():
    # Test the workflow
    workflow = {
        '4': {
            'inputs': {
                'text': 'A beautiful sunset over the ocean',
                'clip': 1
            },
            'class_type': 'CLIPTextEncode'
        },
        '1': {
            'inputs': {
                'vae_name': 'v1-5-pruned-emaonly.safetensors'
            },
            'class_type': 'VAELoader'
        },
        '6': {
            'inputs': {
                'seed': 12345,
                'steps': 20,
                'cfg': 8.0,
                'sampler_name': 'euler',
                'scheduler': 'normal',
                'denoise': 1.0,
                'model': 4,
                'positive': 4,
                'negative': 4,
                'latent_image': 5
            },
            'class_type': 'KSampler'
        },
        '5': {
            'inputs': {
                'width': 512,
                'height': 512,
                'batch_size': 1
            },
            'class_type': 'EmptyLatentImage'
        },
        '8': {
            'inputs': {
                'filename_prefix': 'ComfyUI',
                'images': 7
            },
            'class_type': 'SaveImage'
        },
        '7': {
            'inputs': {
                'samples': 6,
                'vae': 1
            },
            'class_type': 'VAEDecode'
        }
    }

    payload = {
        'prompt': workflow,
        'client_id': 'test'
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post('http://192.168.0.104:8188/prompt', json=payload, timeout=30.0)
            print(f'Status: {response.status_code}')
            print(f'Response: {response.json()}')
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    asyncio.run(test())
