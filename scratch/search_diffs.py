import json

file_path = r"C:\Users\vikas_kvbdg9z\.gemini\antigravity\brain\9f2f1955-0dc4-4f80-81c1-773e1b466ec9\.system_generated\logs\transcript.jsonl"

with open(file_path, 'r', encoding='utf-8') as f:
    for line in f:
        step = json.loads(line)
        if step.get("source") == "MODEL" and "tool_calls" in step:
            for tc in step["tool_calls"]:
                name = tc.get("name")
                args = tc.get("args", {})
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except Exception:
                        pass
                
                target = args.get("TargetFile") or args.get("AbsolutePath")
                if target and "themes.css" in target:
                    print(f"--- Step {step['step_index']} Tool: {name} ---")
                    print("Instruction/Description:", args.get("Instruction") or args.get("Description"))
                    chunks = args.get("ReplacementChunks")
                    if chunks:
                        if isinstance(chunks, str):
                            try:
                                chunks = json.loads(chunks)
                            except Exception:
                                pass
                        for chunk in chunks:
                            if isinstance(chunk, dict):
                                print("TargetContent:\n", chunk.get("TargetContent"))
                                print("ReplacementContent:\n", chunk.get("ReplacementContent"))
                            else:
                                print("Chunk representation:", chunk)
                    code = args.get("CodeContent")
                    if code:
                        print("CodeContent starts with:\n", code[:500])
