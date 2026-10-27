# -*- coding: utf-8 -*-
"""Diagnostics: what Bedrock models/profiles are reachable, and do the configured
judge + embedding models actually respond? Run this before the full pipeline."""
import sys
from pathlib import Path

import boto3

sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "config.py").exists())))
import config as C


def list_profiles():
    br = boto3.client('bedrock', region_name=C.AWS_REGION)
    print(f'\n=== Inference profiles in {C.AWS_REGION} (Claude/Titan) ===')
    try:
        profs = br.list_inference_profiles().get('inferenceProfileSummaries', [])
        for p in profs:
            pid = p.get('inferenceProfileId', '')
            if any(k in pid.lower() for k in ['claude', 'titan', 'embed']):
                print(' ', pid)
    except Exception as e:
        print('  (could not list inference profiles:', e, ')')


def test_chat():
    print(f'\n=== Test judge LLM: {C.BEDROCK_JUDGE_MODEL_ID} ===')
    llm = C.get_bedrock_chat()
    resp = llm.invoke('Reply with exactly: OK')
    print('  Response:', getattr(resp, 'content', resp))


def test_embed():
    print(f'\n=== Test embeddings: {C.BEDROCK_EMBED_MODEL_ID} ===')
    emb = C.get_bedrock_embeddings()
    v = emb.embed_query('hello world')
    print(f'  Embedding dim: {len(v)}')


if __name__ == '__main__':
    print('Region:', C.AWS_REGION)
    list_profiles()
    ok = True
    try:
        test_chat()
    except Exception as e:
        ok = False
        print('  JUDGE FAILED:', type(e).__name__, str(e)[:300])
    try:
        test_embed()
    except Exception as e:
        ok = False
        print('  EMBED FAILED:', type(e).__name__, str(e)[:300])
    # Non-zero exit so this can gate a pipeline run in a script or CI step.
    print('\n' + ('All Bedrock checks passed.' if ok else 'Bedrock checks FAILED - fix before running the pipeline.'))
    sys.exit(0 if ok else 1)
