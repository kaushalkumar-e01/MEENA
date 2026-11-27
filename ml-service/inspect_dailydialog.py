"""
Inspect DailyDialog files in MEENA root directory.
"""
import os
import csv
import re
import json

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def parse_dialog(dialog_str):
    content = dialog_str.strip()
    if content.startswith('[') and content.endswith(']'):
        content = content[1:-1]
    
    # Python-like string tokenization or regex
    # Notice utterances can contain apostrophes inside double quotes or vice-versa
    # Pattern to match single-quoted or double-quoted strings
    pattern = r"(?:'([^']*)'|\"([^\"]*)\")"
    matches = re.findall(pattern, content, flags=re.DOTALL)
    utterances = [m[0] if m[0] else m[1] for m in matches]
    return utterances

for fname in ['train.csv', 'validation.csv', 'test.csv']:
    path = os.path.join(ROOT_DIR, fname)
    if not os.path.exists(path):
        print(f"File not found: {path}")
        continue
    
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f)
        count = 0
        total_utts = 0
        act_mismatch = 0
        mismatch_examples = []
        for i, row in enumerate(reader):
            count += 1
            utts = parse_dialog(row['dialog'])
            total_utts += len(utts)
            act_str = row['act'].strip('[] ')
            acts = act_str.split() if act_str else []
            if len(utts) != len(acts):
                act_mismatch += 1
                if len(mismatch_examples) < 3:
                    mismatch_examples.append((i, len(utts), len(acts), row['dialog'][:180]))
        
        print(f"{fname}: {count} dialogues, {total_utts} utterances, {act_mismatch} act mismatches")
        for idx, u_len, a_len, sample in mismatch_examples:
            print(f"  Mismatch at {idx}: utts={u_len}, acts={a_len}")
            print(f"  Sample: {repr(sample)}")

