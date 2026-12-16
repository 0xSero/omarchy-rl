"""Pi chat framing for the learner image, which does not require SGLang imports."""

import json
import re


def _function(body):
    """Qwen3 Coder parameters are raw strings for the pi bash schema."""
    match = re.fullmatch(r"\s*<function=([^>]+)>(.*?)</function>\s*", body, re.S)
    if not match:
        return json.loads(body)
    name, rest = match.groups()
    args = {}
    while rest.strip():
        param = re.match(r"\s*<parameter=([^>]+)>(.*?)</parameter>", rest, re.S)
        if not param or param[1] in args:
            raise ValueError("invalid tool parameter")
        args[param[1]] = param[2].removeprefix("\n").removesuffix("\n")
        rest = rest[param.end() :]
    return {"name": name, "arguments": args}


def parse_turn(text, parser, turn):
    # The opening think token may already be part of the prompt.
    text = text.removesuffix("<|im_end|>").removesuffix("<|content_model_end_sampling|>")
    text = text.partition("</think>")[2] if "</think>" in text else text
    if "<think>" in text:
        raise ValueError("unfinished reasoning")
    calls = []
    if parser == "inkling2":
        text = re.sub(r"<\|content_thinking\|>.*?<\|end_message\|>", "", text, flags=re.S)
        if "<|content_thinking|>" in text:
            raise ValueError("unfinished reasoning")
        marker = "<|content_invoke_tool_json|>"
        pattern = r"(?:<\|message_model\|>)?[\w.-]*<\|content_invoke_tool_json\|>(.*?)<\|end_message\|>"
    else:
        marker = "<tool_call>"
        pattern = r"<tool_call>(.*?)</tool_call>"

    def extract(match):
        fn = _function(match[1]) if parser == "qwen3_coder" else json.loads(match[1])
        if not isinstance(fn, dict) or not isinstance(fn.get("name"), str):
            raise ValueError("invalid function")
        args = fn.get("arguments", fn.get("args", {}))
        if isinstance(args, str):
            args = json.loads(args)
        if not isinstance(args, dict):
            raise ValueError("invalid arguments")
        calls.append(
            dict(
                id=f"call_{turn}_{len(calls)}",
                type="function",
                function=dict(name=fn["name"], arguments=args),
            )
        )
        return ""

    visible = re.sub(pattern, extract, text, flags=re.S)
    if marker in visible or "</tool_call>" in visible or "<|content_invoke_tool_text|>" in visible:
        raise ValueError("unframed tool call")
    if parser == "inkling2":
        visible = re.sub(r"<\|(?:message_model|content_text|end_message)\|>", "", visible)
    return visible.strip(), calls


def render(tokenizer, messages, tools, prompt=True):
    # SGLang's native Inkling2 renderer lets the model sample <|message_model|>.
    # The override Jinja would otherwise prefill that header (token 200001).
    if getattr(tokenizer, "eos_token_id", None) == 200006:
        prompt = False
    return list(
        tokenizer.apply_chat_template(
            messages, tools=tools, add_generation_prompt=prompt, tokenize=True, return_dict=False
        )
    )


def tool_delta(tokenizer, messages, tools, responses):
    """Retain sampled IDs through EOS, including noncanonical reasoning/whitespace."""
    before = render(tokenizer, messages, tools, False)
    after = render(tokenizer, messages + responses, tools)
    if after[: len(before)] != before:
        raise ValueError("unstable tool-response prefix")
    # LFM3 renders a newline *after* EOS. That newline belongs to the masked suffix.
    eos = tokenizer.eos_token_id
    boundary = len(before) - before[::-1].index(eos)
    return after[boundary:]
