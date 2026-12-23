"""Opt-in loopback-only adapter for an existing Ollama-compatible server."""
import argparse
import http.client
import json
import sys

class InferenceError(Exception):
    pass

def generate(prompt, model, port=11434, timeout=120):
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 16000:
        raise ValueError("prompt must be 1–16000 nonblank characters")
    if not isinstance(model, str) or not model.strip() or len(model) > 200:
        raise ValueError("model name must be 1–200 characters")
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("invalid loopback port")
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"num_ctx": 2048, "num_predict": 256, "temperature": 0.2},
    }).encode("utf-8")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("POST", "/api/generate", body=payload, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise InferenceError(f"local server returned HTTP {response.status}")
        body = response.read(100001)
        if len(body) > 100000:
            raise InferenceError("local server response too large")
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("response"), str):
            raise InferenceError("invalid local server response")
        return data["response"]
    except (OSError, http.client.HTTPException, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise InferenceError("local inference request failed") from exc
    finally:
        conn.close()

def main(argv=None):
    p = argparse.ArgumentParser(description="Ask an already-running local model server")
    p.add_argument("--model", required=True, help="Name of an already installed model")
    p.add_argument("--port", type=int, default=11434)
    args = p.parse_args(argv)
    if sys.stdin.isatty():
        print("Enter prompt, then finish with Ctrl-D:", file=sys.stderr)
    prompt = sys.stdin.read(16001)
    try:
        print(generate(prompt, args.model, args.port))
        return 0
    except (ValueError, InferenceError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
