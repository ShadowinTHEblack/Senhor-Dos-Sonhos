#!/usr/bin/env python3
import re

with open('Web/assets/js/jogador.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace non-ASCII characters ONLY inside string literals
# We need to parse the JavaScript to identify string literals
# This is a simplified approach: replace non-ASCII in string literals only

# Pattern to match string literals (single quotes, double quotes, template literals)
# This is a simplified approach - we'll replace non-ASCII only inside quotes/backticks

def replace_in_strings(content):
    # Pattern to match string literals (single quotes, double quotes, template literals)
    # We'll use a state machine approach
    result = []
    i = 0
    in_single = False
    in_double = False
    in_template = False
    escape_next = False
    
    while i < len(content):
        ch = content[i]
        
        if escape_next:
            result.append(ch)
            escape_next = False
            i += 1
            continue
            
        if ch == '\\':
            result.append(ch)
            escape_next = True
            i += 1
            continue
            
        if ch == "'" and not in_double and not in_template:
            if not in_single:
                in_single = True
            else:
                in_single = False
            result.append(ch)
            i += 1
            continue
            
        if ch == '"' and not in_single and not in_template:
            if not in_double:
                in_double = True
            else:
                in_double = False
            result.append(ch)
            i += 1
            continue
            
        if ch == '`' and not in_single and not in_double:
            if not in_template:
                in_template = True
            else:
                in_template = False
            result.append(ch)
            i += 1
            continue
            
        # If we're inside a string literal, replace non-ASCII
        if (in_single or in_double or in_template) and ord(ch) > 127:
            result.append('\\u{' + format(ord(ch), 'X') + '}')
        else:
            result.append(ch)
        i += 1
    
    return ''.join(result)

content = replace_in_strings(content)

with open('Web/assets/js/jogador.js', 'w', encoding='utf-8') as f:
    f.write(content)

print('Replaced non-ASCII characters in string literals only')