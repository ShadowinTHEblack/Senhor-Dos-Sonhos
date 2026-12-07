#!/usr/bin/env python3
import re

with open('Web/assets/js/jogador.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Check for \u{XXXX} patterns outside string literals
lines = content.split('\n')
for i, line in enumerate(lines, 1):
    # Skip pure comment lines
    stripped = line.strip()
    if stripped.startswith('//'):
        continue
    
    # Check for \u{XXXX} patterns
    matches = list(re.finditer(r'\\u\{[0-9A-Fa-f]+\}', line))
    if matches:
        # Check if they're inside quotes
        in_single = False
        in_double = False
        in_template = False
        escape = False
        for ch in line:
            if ch == '\\':
                pass
            elif ch == "'" and not in_double and not in_template:
                in_single = not in_single
            elif ch == '"' and not in_single:
                in_double = not in_double
            elif ch == '`':
                in_template = not in_template
            elif ch == '\\':
                pass
        
        has_quotes = "'" in line or '"' in line or '`' in line
        if not has_quotes:
            print(f'Line {i+1}: Unicode escape outside string: {line.strip()[:100]}')
            break
else:
    print('No Unicode escapes outside string literals found')