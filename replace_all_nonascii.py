#!/usr/bin/env python3
import re

with open('Web/assets/js/jogador.js', 'r', encoding='utf-8') as f:
    content = f.read()

def replace_non_ascii(match):
    ch = match.group(0)
    return '\\u{' + format(ord(ch), 'X') + '}'

# Replace all non-ASCII characters
content = re.sub(r'[^\x00-\x7F]', replace_non_ascii, content)

with open('Web/assets/js/jogador.js', 'w', encoding='utf-8') as f:
    f.write(content)

print('Replaced all non-ASCII characters with Unicode escapes')