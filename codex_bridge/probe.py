"""One live CLI format/vision check. Sends only a synthetic two-color fixture, executes no actions."""
import argparse
import json
import struct
import tempfile
import zlib
from pathlib import Path
from bridge import run_cli, completion, INSTRUCTION, DEFAULT_MODEL, DEFAULT_EFFORT


def patch(rgb):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    size = 96
    rows = (b"\0" + bytes(rgb)*size)*size
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--effort", choices=["low", "medium", "high"], default=DEFAULT_EFFORT)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rua-probe-") as folder:
        tmp = Path(folder)
        images = [tmp / "a.png", tmp / "b.png"]
        images[0].write_bytes(patch((0,0,255)))
        images[1].write_bytes(patch((255,0,0)))
        prompt = INSTRUCTION + json.dumps({
            "tools":[{"type":"function","function":{"name":"finish","description":"End the test.",
                "parameters":{"type":"object","properties":{"status":{"type":"string"},
                    "summary":{"type":"string"}},"required":["status","summary"]}}}],
            "messages":[{"role":"user","content":[{"type":"text","text":
                "Format check only. Return one finish call with status success and summary "
                "the English primary color names of the two attachments, lowercase, separated "
                "by a comma and no spaces."},{"attachment_index":1},{"attachment_index":2}]}]})
        print("Probing", args.model, args.effort, flush=True)
        reply, counts = run_cli(prompt,images,tmp,args.model,args.effort,180)
        funcs = completion("fast",args.model,reply,counts)["choices"][0]["message"].get("tool_calls",[])
        if len(funcs)!=1 or funcs[0]["function"]["name"]!="finish":
            raise SystemExit("FAIL: expected exactly one finish call")
        result = json.loads(funcs[0]["function"]["arguments"])
        print("vision result:",result.get("summary"),"usage:",counts)
        if result != {"status":"success","summary":"blue,red"}:
            raise SystemExit("FAIL: unexpected argument or image order")
        print("PASS: CLI JSONL, schema and two-image order")
