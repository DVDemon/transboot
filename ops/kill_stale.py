#!/usr/bin/env python3
"""Останавливает процессы по подстрокам в командной строке, не задевая сам себя.

Нужен, потому что pkill -f с шаблоном из текста текущей команды убивает
собственную оболочку.

Использование:
    python3 ops/kill_stale.py media_service.py media.launch
"""

import glob
import os
import signal
import sys


def main(patterns):
    me = os.getpid()
    killed = []
    for path in glob.glob('/proc/[0-9]*/cmdline'):
        try:
            pid = int(path.split('/')[2])
        except (IndexError, ValueError):
            continue
        if pid == me:
            continue
        try:
            cmd = open(path, 'rb').read().replace(b'\0', b' ').decode('utf-8', 'ignore')
        except (IOError, OSError):
            continue
        if not cmd:
            continue
        # не трогаем себя, свою оболочку и сам скрипт
        if 'kill_stale.py' in cmd or cmd.startswith('bash -c'):
            continue
        if any(p in cmd for p in patterns):
            try:
                os.kill(pid, signal.SIGTERM)
                killed.append((pid, cmd[:70]))
            except OSError:
                pass
    for pid, cmd in killed:
        print('killed %d: %s' % (pid, cmd))
    if not killed:
        print('nothing to kill')


if __name__ == '__main__':
    main(sys.argv[1:])
