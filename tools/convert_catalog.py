"""One-time, explicit conversion of the owner's exact legacy snapshot.
Never accepts arbitrary uploads. Run in a disposable environment without credentials.
This does not establish the dataset's third-party redistribution license.
"""
import hashlib
import pickle
from pathlib import Path
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"anime_df.pkl"
TARGET=ROOT/"data/catalog.csv"
EXPECTED="21ff281bb3c2c8d071f9e637147ef072895efd7e"
COLS=["anime_id","name","genre","type","episodes","rating","members","tags"]

def main():
    raw=SOURCE.read_bytes()
    digest=hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
    if digest!=EXPECTED:
        raise ValueError("Unknown legacy snapshot; refusing pickle deserialization")
    # Explicit owner-supplied, pinned source only; runtime never invokes pickle.
    frame=pickle.loads(raw)
    if not isinstance(frame,pd.DataFrame) or len(frame)!=12017 or not set(COLS)<=set(frame.columns):
        raise ValueError("Unexpected source schema")
    frame=frame[COLS].copy()
    ids=pd.to_numeric(frame.anime_id,errors="raise")
    if ids.isna().any() or (ids<=0).any() or (ids%1!=0).any() or ids.duplicated().any():
        raise ValueError("Invalid or duplicate anime identifiers")
    frame["anime_id"]=ids.astype(int)
    TARGET.parent.mkdir(exist_ok=True)
    frame.to_csv(TARGET,index=False,encoding="utf-8")
    print(f"Converted {len(frame)} rows, {frame.name.nunique()} unique titles")

if __name__=="__main__":
    main()
