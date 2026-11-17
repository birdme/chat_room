import sys, os, base64

def write_file(path, content):
    os.makedirs(os.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)
    print(f'OK: {path}')


if __name__ == '__main__':
    path = sys.argv[1]
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        data = f.read()
    write_file(path, data)
