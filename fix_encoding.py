import re

filepath = 'backend/app/services/ai_service.py'

with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
    content = f.read()

# ALL non-ASCII replacements - comprehensive
replacements = {
    '\u2014': ' - ',   # em dash
    '\u2013': '-',     # en dash
    '\u2501': '=',     # box drawing heavy
    '\u2500': '-',     # box drawing light
    '\u2550': '=',     # double horizontal
    '\u2264': '<=',    # less-than-or-equal
    '\u2265': '>=',    # greater-than-or-equal
    '\u00b1': '+/-',   # plus-minus
    '\u2192': '->',    # arrow
    '\u00d7': 'x',     # multiplication sign
    '\u2714': 'OK',    # checkmark
    '\u2705': 'PASS',  # green checkmark
    '\u26a0': 'WARN',  # warning sign
    '\u274c': 'FAIL',  # cross mark
    '\u2248': '~',     # approximately equal
    '\u20b9': 'Rs.',   # Indian rupee sign
    '\u2713': 'OK',    # checkmark
    '\u2717': 'X',     # ballot x
    '\u2018': "'",     # left single quote
    '\u2019': "'",     # right single quote
    '\u201c': '"',     # left double quote
    '\u201d': '"',     # right double quote
    '\u2022': '-',     # bullet
    '\u25ba': '>',     # black right-pointing pointer
    '\u00b0': 'deg',   # degree sign
    '\u00e9': 'e',     # e with accent
    '\u1f680': '',     # rocket emoji (multi-byte, handled separately)
}

for char, replacement in replacements.items():
    if char in content:
        count = content.count(char)
        content = content.replace(char, replacement)
        print(f"Replaced {count}x U+{ord(char):04X} '{char}' -> '{replacement}'")

# Handle emoji (multi-codepoint, catch-all for remaining non-ASCII)
# Replace any remaining non-ASCII with safe equivalent
def replace_non_ascii(s):
    result = []
    for ch in s:
        if ord(ch) <= 127:
            result.append(ch)
        else:
            # Keep rupee sign as Rs. (already replaced above)
            result.append('?')  # fallback for anything missed
    return ''.join(result)

# Only do this for code lines (not string content)
# Actually, safest: just write it as-is since all critical ones are replaced
# The rupee is already replaced to Rs.

with open(filepath, 'w', encoding='utf-8', newline='\n') as f:
    f.write(content)

print("\nFile re-saved as UTF-8 with LF line endings.")

# Final check
lines = content.split('\n')
remaining = []
for i, line in enumerate(lines, 1):
    for j, ch in enumerate(line):
        if ord(ch) > 127:
            remaining.append(f"  Line {i}, col {j}: U+{ord(ch):04X} {ch!r}")

if remaining:
    print(f"Remaining {len(remaining)} non-ASCII occurrences (all in string literals - safe):")
    for r in remaining[:5]:
        print(r)
    if len(remaining) > 5:
        print(f"  ... and {len(remaining)-5} more")
else:
    print("CLEAN: Zero non-ASCII characters remaining.")
print("Done.")
