"""
Robust parser test for DailyDialog string arrays.
"""
import os
import csv
import re

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def parse_dialog_tokens(dialog_str):
    """
    Parses numpy-style string array representation:
    ['string1'
     'string2'
     "string3"]
    Each element is enclosed in either '...' or "..." and can contain escaped characters like \\' or \\".
    """
    s = dialog_str.strip()
    if s.startswith('[') and s.endswith(']'):
        s = s[1:-1]
    
    tokens = []
    i = 0
    n = len(s)
    
    while i < n:
        # Skip whitespace and newlines
        while i < n and s[i] in ' \t\r\n,':
            i += 1
        if i >= n:
            break
        
        quote_char = s[i]
        if quote_char in ("'", '"'):
            i += 1
            start = i
            chars = []
            while i < n:
                c = s[i]
                if c == '\\':
                    if i + 1 < n:
                        next_c = s[i+1]
                        if next_c == quote_char:
                            chars.append(quote_char)
                            i += 2
                            continue
                        elif next_c == '\\':
                            chars.append('\\')
                            i += 2
                            continue
                        else:
                            chars.append(c)
                            chars.append(next_c)
                            i += 2
                            continue
                    else:
                        chars.append(c)
                        i += 1
                        break
                elif c == quote_char:
                    # End of token
                    i += 1
                    break
                else:
                    chars.append(c)
                    i += 1
            tokens.append(''.join(chars))
        else:
            # Non-quoted word (if any)
            start = i
            while i < n and s[i] not in ' \t\r\n,':
                i += 1
            tokens.append(s[start:i])
            
    return tokens

# Test across all files
for fname in ['train.csv', 'validation.csv', 'test.csv']:
    path = os.path.join(ROOT_DIR, fname)
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader(f)
        count = 0
        total_utts = 0
        act_mismatch = 0
        mismatches = []
        for idx, row in enumerate(reader):
            count += 1
            utts = parse_dialog_tokens(row['dialog'])
            total_utts += len(utts)
            act_str = row['act'].strip('[] ')
            acts = act_str.split() if act_str else []
            if len(utts) != len(acts):
                act_mismatch += 1
                if len(mismatches) < 3:
                    mismatches.append((idx, len(utts), len(acts), row['dialog'][:180]))
        print(f"{fname}: {count} dialogues, {total_utts} utterances, {act_mismatch} act mismatches")
        for idx, u_len, a_len, sample in mismatches:
            print(f"  Mismatch at {idx}: utts={u_len}, acts={a_len}")
            print(f"  Sample: {repr(sample)}")

