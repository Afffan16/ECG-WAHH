"""Streamlit page: look up a stored recording by its sample ID.

Run (from this folder):  .\\.venv\\Scripts\\python.exe -m streamlit run viewer.py
"""
import json
import os
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

DB_PATH = Path(os.environ.get("ECG_DB", Path(__file__).resolve().with_name("ecg.db")))

st.set_page_config(page_title="WAHHECG record viewer")
st.title("WAHHECG record viewer")
st.caption("Student project. Not a medical device: results say nothing reliable about anyone's health.")
rid = st.number_input("Sample ID (shown on the device)", min_value=1000, max_value=9999, step=1)

if st.button("Show record"):
    if not DB_PATH.exists():
        st.error("No recordings yet: the database is created when the API receives its first record.")
        st.stop()
    con = sqlite3.connect(DB_PATH.resolve().as_uri() + "?mode=ro", uri=True)  # the viewer can only read
    row = con.execute("SELECT created_at, device_id, fs, samples, bpm_device, label, bpm, details "
                      "FROM records WHERE id = ?", (int(rid),)).fetchone()
    con.close()
    if row is None:
        st.error("No record with that ID.")
    else:
        created, device, fs, samples, bpm_device, label, bpm, details = row
        x = json.loads(samples)
        details = json.loads(details)
        st.subheader(label if bpm is None else f"{label}: {bpm:.0f} BPM")
        st.write(f"Recorded {created} (UTC) by `{device}`. Device's own estimate: "
                 f"{bpm_device if bpm_device else '-'} BPM.")
        st.line_chart(pd.DataFrame({"ECG (ADC counts)": x}, index=np.arange(len(x)) / fs),
                      x_label="Time (s)", y_label="ADC counts")
        cnn = details.get("cnn")
        if isinstance(cnn, dict) and cnn.get("beats"):
            st.write(f"CNN beat classes ({cnn['model']}, ectopic threshold {cnn['threshold']:.2f}):")
            st.dataframe(pd.DataFrame(cnn["beats"]).rename(columns={
                "t": "time (s)", "class": "class", "p": "probability", "p_ectopic": "P(ectopic)"}),
                hide_index=True)
        with st.expander("All details"):
            st.json(details)
