import json
from pathlib import Path

CONFIG = json.loads(Path('config.json').read_text())

if __name__ == '__main__':
    print(CONFIG['modules'])
