import sys, os
path = sys.argv[1]
with open(path, 'w', encoding='utf-8') as f:
    for line in sys.stdin:
        f.write(line)
print('OK:', path)
