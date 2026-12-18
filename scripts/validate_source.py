from source_audit import validate
from project_config import ROOT,save
if __name__=='__main__':
    result=validate();save(ROOT/'qa/source_gate.json',result);print(result)
