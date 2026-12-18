import argparse
from pathlib import Path
from source_audit import record
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('answer',type=Path);print(record(p.parse_args().answer))
