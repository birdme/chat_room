import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
with open('D:/chat_room/_test_write.txt', 'w', encoding='utf-8') as f:
    f.write('测试写入成功\n')
print('written')