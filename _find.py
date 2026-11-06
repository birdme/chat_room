
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

content = open('D:/chat_room/detailed_design.md', 'r', encoding='utf-8').read()
lines = content.split(chr(10))

# Find chapter 4 start
start = None
for i, line in enumerate(lines):
    if line.strip().startswith('## 4.') and ('聊天' in line or '文件' in line):
        start = i
        print(f'start at {i+1}: {repr(line)}')
        break

# Find the --- after chapter 4
end = None
for i in range(start+1, len(lines)):
    if lines[i].strip() == '---':
        end = i
        print(f'end at {i+1}: {repr(lines[i])}')
        break

print(f'Chapter 4 spans lines {start+1} to {end+1}')
