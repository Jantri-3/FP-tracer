"""Execute unchanged notebook cell 38 and compare its labels to our classifier.

Requires the optional analysis environment. This reproduces the released cell,
not the whole paper. Zero entropy is intentionally outside original pd.cut bins.
"""
import contextlib
import io
import json
from pathlib import Path
import pandas as pd
from analysis import ROOT,classify,LEVELS

nb=json.loads((ROOT/'reference'/'Donothing_scan_analysis.ipynb').read_text(encoding='utf-8'))
df=pd.read_csv(ROOT/'reference'/'Entropy.csv')
namespace={'Entropy':df.copy()}
with contextlib.redirect_stdout(io.StringIO()):
    exec(''.join(nb['cells'][38]['source']),namespace)
original=namespace['Entropy']['level']
checked=0
for hn,label in zip(df['joint_H_n'],original):
    ours=classify(float(hn))
    if pd.isna(label):
        assert ours in ('Zero entropy','Above original range')
    else:
        assert str(label)==ours,(hn,label,ours)
    checked+=1
out=ROOT/'reference_analysis';out.mkdir(exist_ok=True)
namespace['Entropy'][['Vectors','joint_H','joint_H_n','level']].to_csv(out/'unchanged_cell_38_labels.csv',index=False)
print('Unchanged original notebook cell 38 agrees on '+str(checked)+' reference rows, including its excluded zero values.')
