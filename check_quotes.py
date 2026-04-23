import re

content = open('backend/app/services/ai_service.py', encoding='utf-8').read()
positions = [(m.start(), m.group()) for m in re.finditer('"""', content)]
print(f'Total triple-quotes: {len(positions)}')
for i, (pos, q) in enumerate(positions[:30]):
    line = content[:pos].count('\n') + 1
    snippet = content[pos:pos+60].replace('\n','\\n')
    print(f'  #{i+1}: line {line} => {snippet[:50]}')
print()
if len(positions) % 2 != 0:
    print("ODD number of triple-quotes => unclosed string!")
else:
    print("Even number - all strings closed.")
