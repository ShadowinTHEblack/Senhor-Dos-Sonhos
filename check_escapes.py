#!/usr/bin/env python3
import re

with open('Web/assets/js/jogador.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Find all \u{XXXX} sequences
matches = list(re.finditer(r'\\u\{[0-9A-Fa-f]+\}', content))
print(f'Total \\u{{XXXX}} sequences: {len(matches)}')

# Check each one to see if it's inside a string literal
for i, match in enumerate(re.finditer(r'\\u\{[0-9A-Fa-f]+\}', content)):
    pos = match.start()
    # Check context - 50 chars before and after
    start = max(0, pos - 50)
    end = min(len(content), pos + 50)
    context = content[start:end]
    print(f'Match {i+1}: ...{context}...')
    print()