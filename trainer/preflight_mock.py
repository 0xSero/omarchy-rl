"""CPU-only SGLang and pi wire fixture. A four-token LM independently scores its outputs."""

import json
import math
from types import SimpleNamespace

import httpx
import torch


class MockServer(torch.nn.Module):
    eos_token_id = 2

    def __init__(self):
        super().__init__()
        self.logits = torch.nn.Parameter(torch.zeros(4), requires_grad=False)
        self.version = "default"
        self.loaded = None

    def forward(self, input_ids, use_cache, logits_to_keep):
        return SimpleNamespace(logits=self.logits.expand(1, len(logits_to_keep), 4))

    def apply_chat_template(self, messages, **kwargs):
        ids = [0, len(messages[1]["content"])]
        for message in messages[2:]:
            ids.extend([1, 2, 0] if message["role"] == "assistant" else [0])
        return ids

    def decode(self, ids, **kwargs):
        if ids[0] == 1:
            return "inspect</think><tool_call><function=bash><parameter=command>pwd</parameter></function></tool_call><|im_end|>"
        return "</think>Done.<|im_end|>"

    async def handle(self, request):
        body = json.loads(request.content)
        path = request.url.path
        result = {"success": True}
        if path == "/v1/chat/completions":
            result = {"choices": [{"prompt_token_ids": self.apply_chat_template(body["messages"])}]}
        elif path == "/episodes/reset":
            result = dict(episode_id="test", messages=[{}, {"content": "inspect"}], tools=[])
        elif path.endswith("/turn"):
            if body["tool_calls"]:
                result = dict(done=False, tool_messages=[dict(role="tool", content="EXIT=0")])
            else:
                result = dict(done=True, reward=1, termination="stop", tool_messages=[])
        elif path == "/generate":
            if "lora_path" in body and body["lora_path"] != self.loaded:
                return httpx.Response(400)
            lp = -math.log(3 + (math.exp(-1) if "lora_path" in body else 1))
            ids = body["input_ids"]
            output = [1 if len(ids) == 2 else 3, 2]
            meta = dict(finish_reason=dict(type="stop", matched=2))
            if "logprob_start_len" in body:
                output = [3]
                start = body["logprob_start_len"]
                meta.update(
                    input_token_logprobs=[[None, ids[start], None]]
                    + [[lp, i, None] for i in ids[start + 1 :]],
                    finish_reason=dict(type="length"),
                )
            meta.update(
                output_token_logprobs=[[lp, i, None] for i in output],
                completion_tokens=len(output),
                weight_version=self.version,
                weight_versions=[dict(version=self.version, start=0, end=len(output))],
            )
            result = dict(output_ids=output, meta_info=meta)
        elif path == "/load_lora_adapter":
            self.loaded = body["lora_name"]
            self.logits[0] = -1
        elif path == "/update_weight_version":
            self.version = result["new_version"] = body["new_version"]
        elif path == "/unload_lora_adapter":
            self.loaded = None
        elif not path.endswith("/close"):
            raise AssertionError(path)
        return httpx.Response(200, json=result)
