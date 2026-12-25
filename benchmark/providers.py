"""One request per inference. Hosted credentials only go to fixed HTTPS origins."""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request

HOSTED = {
    "openai": ("https://api.openai.com/v1/responses", "OPENAI_API_KEY"),
    "anthropic": ("https://api.anthropic.com/v1/messages", "ANTHROPIC_API_KEY"),
}
LOCAL = "http://127.0.0.1:8080/v1/chat/completions"


def add_arguments(parser):
    parser.add_argument("--model", required=True)
    parser.add_argument("--provider", choices=["compatible", *HOSTED], default="compatible",
                        help="defaults to a local Chat Completions server")
    parser.add_argument("--endpoint", help="Chat Completions URL for --provider compatible")
    parser.add_argument("--key-env", help="bearer token variable for --provider compatible")
    parser.add_argument("--max-tokens", type=int, help="output cap (hosted 2048, compatible 256)")


def validate_endpoint(parser, args):
    if args.provider in HOSTED:
        if args.endpoint is not None or args.key_env is not None:
            parser.error("--endpoint and --key-env require --provider compatible")
        args.endpoint, args.key_env = HOSTED[args.provider]
    elif args.endpoint is None:
        args.endpoint = LOCAL
    if args.max_tokens is None:
        args.max_tokens = 2048 if args.provider in HOSTED else 256
    if args.max_tokens < 1:
        parser.error("--max-tokens must be positive")
    if args.key_env:
        key = os.getenv(args.key_env, "")
        if not key or not key.isascii() or not key.isprintable() or key != key.strip():
            variable = args.key_env if args.provider in HOSTED else "the selected variable"
            parser.error(f"missing or invalid API key in {variable}")
    endpoint = urllib.parse.urlsplit(args.endpoint)
    local = endpoint.hostname in ("localhost", "127.0.0.1", "::1")
    if not endpoint.hostname or not (endpoint.scheme == "https" or (local and endpoint.scheme == "http")):
        parser.error("use HTTPS or local HTTP")


def metadata(args):
    return dict(model=args.model, provider=args.provider, max_tokens=args.max_tokens)


def request_body(model, frames, prompt, provider="compatible", max_tokens=256, *, effort=None):
    text_type = "input_text" if provider == "openai" else "text"
    content = [{"type": text_type, "text": prompt}]
    for frame in frames:
        data = base64.b64encode(frame).decode("ascii")
        if provider == "anthropic":
            content.append(dict(type="image", source=dict(type="base64", media_type="image/jpeg",
                                                          data=data)))
        elif provider == "openai":
            content.append(dict(type="input_image", image_url="data:image/jpeg;base64," + data))
        else:
            content.append(dict(type="image_url", image_url=dict(url="data:image/jpeg;base64," + data)))
    messages = [dict(role="user", content=content)]
    if provider == "openai":
        body = dict(model=model, input=messages, max_output_tokens=max_tokens, store=False)
        if effort is not None:
            body["reasoning"] = {"effort": effort}
        return body
    body = dict(model=model, messages=messages, max_tokens=max_tokens)
    if effort is not None:
        if provider != "anthropic":
            raise ValueError("effort is only supported on hosted providers")
        body["output_config"] = {"effort": effort}
    if provider == "compatible":
        body["temperature"] = 0
    return body


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class IncompleteResponse(ValueError):
    """Only expose standard status labels, never arbitrary provider error bodies."""


def answer(provider, result):
    if provider == "openai":
        if result["status"] != "completed":
            raise IncompleteResponse("incomplete")
        blocks = [block for item in result["output"] if item["type"] == "message"
                  for block in item["content"]]
        if not blocks or any(b["type"] != "output_text" for b in blocks):
            raise IncompleteResponse("no text or refusal")
        text = "\n".join(b["text"] for b in blocks)
    elif provider == "anthropic":
        if result["stop_reason"] != "end_turn":
            raise IncompleteResponse("incomplete")
        text = "\n".join(b["text"] for b in result["content"] if b["type"] == "text")
    else:
        choice = result["choices"][0]
        if choice.get("finish_reason") not in (None, "stop"):
            reason = choice["finish_reason"]
            safe = reason if reason in ("length", "content_filter", "tool_calls") else "other"
            raise IncompleteResponse(safe)
        text = choice["message"]["content"]
    if not isinstance(text, str) or not text.strip():
        raise IncompleteResponse("empty")
    return text, result.get("usage", {})


def predict(args, frames, prompt):
    headers = {"Content-Type": "application/json"}
    if args.provider == "anthropic":
        headers["x-api-key"] = os.environ[args.key_env]
        headers["anthropic-version"] = "2026-10-21"
    elif args.key_env:
        headers["Authorization"] = "Bearer " + os.environ[args.key_env]
    payload = json.dumps(request_body(args.model, frames, prompt, args.provider, args.max_tokens,
                                      effort=getattr(args, "effort", None)))
    request = urllib.request.Request(args.endpoint, data=payload.encode(), headers=headers)
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=300) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        if args.provider in HOSTED and exc.code in (400, 401, 402, 403, 404, 429):
            raise SystemExit(f"{args.provider} HTTP {exc.code}, stopping before more calls") from None
        raise
    try:
        return answer(args.provider, result)
    except IncompleteResponse as exc:
        exc.usage = result.get("usage", {})
        raise
