"""Exercise the real pinned Responses adapter over an in-memory HTTP transport."""
import json
from pathlib import Path
import tempfile
import unittest
import httpx
from openai import AsyncOpenAI
from agents.models.openai_responses import OpenAIResponsesModel
from test_runtime import Broker, report
from strix_recon_v2.runtime import run


class SDKTests(unittest.IsolatedAsyncioTestCase):
    async def test_actual_sdk_request_serialization_and_token_details(self):
        requests=[]
        steps=[('recon_get',{'resource':'/'}),('begin_assessment',{'reason':'done'}),('submit_recon_report',report())]
        def handler(request):
            body=json.loads(request.content);requests.append(body)
            name,args=steps[len(requests)-1]
            return httpx.Response(200,json=dict(id=f'resp-{len(requests)}',object='response',created_at=0,
                model='offline-script',status='completed',parallel_tool_calls=False,tools=[],tool_choice='auto',
                output=[dict(type='function_call',id=f'fc-{len(requests)}',call_id=f'call-{len(requests)}',
                             name=name,arguments=json.dumps(args),status='completed')],
                usage=dict(input_tokens=100,output_tokens=10,total_tokens=110,
                           input_tokens_details=dict(cached_tokens=20),output_tokens_details=dict(reasoning_tokens=0))))
        async with AsyncOpenAI(api_key='offline-placeholder',max_retries=0,
                http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler))) as client:
            with tempfile.TemporaryDirectory() as tmp:
                meta=await run(folder=Path(tmp)/'run',broker=Broker(),model=OpenAIResponsesModel(model='gpt-6-luna',openai_client=client))
                self.assertEqual(meta['input_tokens'],300)
                self.assertEqual(meta['cached_tokens'],60)
                self.assertEqual(meta['reasoning_tokens'],0)
        self.assertEqual(len(requests),3)
        self.assertIn('Original untrusted source',json.dumps(requests[-1]['input']))
        self.assertEqual(requests[-1]['reasoning']['effort'],'none')
        self.assertEqual(requests[-1]['max_output_tokens'],4096)
        self.assertNotIn('previous_response_id',requests[-1])
