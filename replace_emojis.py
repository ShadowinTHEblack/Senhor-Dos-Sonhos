#!/usr/bin/env python3
with open('Web/assets/js/jogador.js', 'r', encoding='utf-8') as f:
    content = f.read()

replacements = {
    '📍': '\\u{1F4CD}',
    '⚡': '\\u{26A1}',
    '🕒': '\\u{1F552}',
    '💼': '\\u{1F4BC}',
    '⭐': '\\u{2B50}',
    '🌙': '\\u{1F319}',
    '🔮': '\\u{1F52E}',
    '📜': '\\u{1F4DC}',
    '🕯️': '\\u{1F56F}',
    '🗝️': '\\u{1F5DD}',
    '⚗️': '\\u{2697}',
    '⏳': '\\u{23F3}',
    '✨': '\\u{2728}',
    '🌈': '\\u{1F308}',
    '☁️': '\\u{2601}',
    '👻': '\\u{1F47B}',
    '💀': '\\u{1F480}',
    '🕷️': '\\u{1F577}',
    '🌪️': '\\u{1F32A}',
    '🔥': '\\u{1F525}',
    '🟢': '\\u{1F7E2}',
    '⚪': '\\u{26AA}',
    '💤': '\\u{1F4A4}',
    '🔒': '\\u{1F512}',
    '⚠️': '\\u{26A0}',
    '💓': '\\u{1F493}',
    '💫': '\\u{1F4AB}',
    '🌟': '\\u{1F31F}',
    '💀': '\\u{1F480}',
    '🕷️': '\\u{1F577}',
    '🌪️': '\\u{1F32A}',
    '🔥': '\\u{1F525}',
    '💚': '\\u{1F49A}',
    '🌈': '\\u{1F308}',
    '✨': '\\u{2728}',
    '🌙': '\\u{1F319}',
    '👻': '\\u{1F47B}',
    '💀': '\\u{1F480}',
    '🕷️': '\\u{1F577}',
    '🌪️': '\\u{1F32A}',
    '🔥': '\\u{1F525}',
    '💚': '\\u{1F49A}',
    '🌈': '\\u{1F308}',
    '✨': '\\u{2728}',
    '🌙': '\\u{1F319}',
    '👻': '\\u{1F47B}',
    '💀': '\\u{1F480}',
    '🕷️': '\\u{1F577}',
    '🌪️': '\\u{1F32A}',
    '🔥': '\\u{1F525}',
}

with open('Web/assets/js/jogador.js', 'r', encoding='utf-8') as f:
    content = f.read()

for emoji, escape in replacements.items():
    content = content.replace(emoji, escape)

with open('Web/assets/js/jogador.js', 'w', encoding='utf-8') as f:
    f.write(content)

print('Replaced emojis with Unicode escapes')