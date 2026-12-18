import argparse
from source_audit import seal
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=int,choices=[1,2]);print(seal(p.parse_args().stage))
