#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import codecs

def write_file(file_path, content):
    with codecs.open(file_path, 'w', 'utf-8') as f:
        f.write(content)

def read_file(file_path):
    with codecs.open(file_path, 'r', 'utf-8') as f:
        return f.read()

if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(1)
    file_path = sys.argv[1]
    if len(sys.argv) > 2:
        write_file(file_path, sys.argv[2])
        print('OK')
    else:
        print(read_file(file_path))
