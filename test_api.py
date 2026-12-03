#!/usr/bin/env python3
"""
Test script to debug the ComfyUI generation endpoint
"""
import asyncio
import httpx
import json

# Test 1: Direct ComfyUI connection
async def test_direct_comfyui():
    print("=== Test 1: Direct ComfyUI Connection ===")
    workflow = {
        '4': {
            'inputs': {
                'text': 'A beautiful sunset',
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
            return True
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()
        return False

# Test 2: Backend API endpoint
async def test_backend_api():
    print("\n=== Test 2: Backend API Endpoint ===")
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                'http://localhost:8000/api/comfyui/generate?project_id=1',
                data={
                    'workflow_id': 'text_to_image',
                    'prompt': 'A beautiful sunset',
                    'seed': 12345
                },
                timeout=30.0
            )
            print(f'Status: {response.status_code}')
            if response.status_code == 200:
                print(f'Response: {response.json()}')
                return True
            else:
                print(f'Response: {response.text}')
                return False
    except Exception as e:
        print(f'Error: {e}')
        import traceback
        traceback.print_exc()
        return False

async def main():
    print("Starting tests...\n")
    result1 = await test_direct_comfyui()
    result2 = await test_backend_api()
    print(f"\n=== Results ===")
    print(f"Direct ComfyUI: {'PASS' if result1 else 'FAIL'}")
    print(f"Backend API: {'PASS' if result2 else 'FAIL'}")

if __name__ == '__main__':
    asyncio.run(main())
