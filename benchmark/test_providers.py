"""No credentials or network required."""
import json
import unittest
import urllib.error
from unittest.mock import patch

import paired
import providers
import watch


class Providers(unittest.TestCase):
    def options(self, name, *extra):
        return watch.options(["--provider", name, "--model", "vision", "--out", "result.json",
                              *extra])

    def exchange(self, provider, payload):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "openai-secret",
                                       "ANTHROPIC_API_KEY": "claude-secret"}), \
                patch("urllib.request.build_opener") as opener:
            args = self.options(provider)
            response = opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(payload).encode()
            answer = paired.predict(args, [b"image"], "describe")
            opener.assert_called_once_with(providers.NoRedirect)
            req = opener.return_value.open.call_args.args[0]
            self.assertNotIn("secret", req.data.decode())
            self.assertNotIn("secret", json.dumps(providers.metadata(args)))
            return req, json.loads(req.data), answer

    def test_openai_responses(self):
        usage = {"output_tokens": 10}
        req, body, answer = self.exchange("openai", {
            "status": "completed", "usage": usage,
            "output": [{"type": "reasoning"}, {"type": "message", "content": [
                {"type": "output_text", "text": "touch ITEM"}]}]})
        self.assertEqual(req.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(req.get_header("Authorization"), "Bearer openai-secret")
        self.assertFalse(req.has_header("X-api-key"))
        self.assertFalse(body["store"])
        self.assertEqual(body["max_output_tokens"], 2048)
        self.assertEqual(body["input"][0]["content"], [
            {"type": "input_text", "text": "describe"},
            {"type": "input_image", "image_url": "data:image/jpeg;base64,aW1hZ2U="}])
        self.assertEqual(answer, ("touch ITEM", usage))

    def test_claude_messages(self):
        req, body, answer = self.exchange("anthropic", {
            "stop_reason": "end_turn",
            "content": [{"type": "thinking"}, {"type": "text", "text": "touch ITEM"}]})
        self.assertEqual(req.full_url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(req.get_header("X-api-key"), "claude-secret")
        self.assertTrue(req.has_header("Anthropic-version"))
        self.assertFalse(req.has_header("Authorization"))
        self.assertNotIn("temperature", body)
        self.assertEqual(body["max_tokens"], 2048)
        self.assertEqual(body["messages"][0]["content"], [
            {"type": "text", "text": "describe"},
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                         "data": "aW1hZ2U="}}])
        self.assertEqual(answer, ("touch ITEM", {}))

    def test_no_secret_redirect_or_missing_keys(self):
        with patch("sys.stderr"), patch.dict("os.environ", {}, clear=True):
            for name, (_, env) in providers.HOSTED.items():
                with self.assertRaises(SystemExit):
                    self.options(name)
                with patch.dict("os.environ", {env: "secret"}):
                    for flag, value in [("--endpoint", "https://example.com"),
                                        ("--key-env", env), ("--max-tokens", "0")]:
                        with self.assertRaises(SystemExit):
                            self.options(name, flag, value)

    def test_compatible_default_and_text_only(self):
        args = self.options("compatible")
        self.assertEqual(args.max_tokens, 256)
        self.assertEqual(args.endpoint, providers.LOCAL)
        self.assertIsNone(args.key_env)
        for provider in providers.HOSTED:
            obj = providers.request_body("vision", [], "hello", provider, 512)
            content = obj["input" if provider == "openai" else "messages"][0]["content"]
            self.assertEqual(len(content), 1)
            self.assertEqual(content[0]["text"], "hello")
            self.assertIn(512, obj.values())

    def test_partial_output_cannot_be_executed(self):
        for name, result in [
            ("anthropic", {"stop_reason": "max_tokens", "content": [{"type": "text", "text": "ok"}]}),
            ("openai", {"status": "incomplete"}),
            ("openai", {"status": "completed", "output": [
                {"type": "message", "content": [{"type": "refusal"}]}]}),
        ]:
            with self.assertRaises(providers.IncompleteResponse):
                providers.answer(name, result)

    def test_stop_on_bad_credentials_without_reporting_body(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "secret"}), \
                patch("urllib.request.build_opener") as opener:
            opener.return_value.open.side_effect = urllib.error.HTTPError(
                "url", 401, "private", {}, None)
            with self.assertRaises(SystemExit) as error:
                paired.predict(self.options("openai"), [], "answer")
            self.assertIn("401", str(error.exception))
            self.assertNotIn("private", str(error.exception))
