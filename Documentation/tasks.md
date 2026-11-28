# Tasks: WAHHECG portable Wi-Fi ECG monitor

- [x] 1. Create `WAHHECG/SOFTWARE` and `WAHHECG/HARDWARE`, `.gitignore`, requirements files
- [x] 2. Server signal code: `ecg_signal.py`, `device_format.py`, `physionet.py`, `synthetic_ecg.py`
- [x] 3. Classifier with rules and CNN hook: `classifier.py`, `cnn_model.py`
- [x] 4. Flask API `app.py` and Streamlit `viewer.py`
- [x] 5. Device mirror and tools: `device_model.py`, `simulate_device.py`, `send_test_record.py`, `evaluate_physionet.py`, `make_proteus_ecg.py`
- [x] 6. pytest suite for classifier, API, protocol and CNN (60 tests pass)
- [x] 7. Uno firmware `uno_ecg.ino`; compiled, 1,543 bytes global RAM
- [x] 8. ESP32 firmware `esp32_bridge.ino`, `secrets.example.h`; compiled on esp32 core 4.0.0
- [x] 9. Bring-up sketches (H3, H4, H5, H6, B3.4, 8.1); all compiled
- [x] 10. CNN: `build_dataset.py`, `train_cnn.py`, `compare_beats.py`; trained, exported, results in `ml/results`
- [x] 11. PhysioNet evaluation and device simulator run against the live server
- [x] 12. Hardware images: 20 components, 7 wiring images, block and circuit diagrams; rendered and inspected
- [x] 13. `HARDWARE/README.md`
- [x] 14. `SOFTWARE/README.md` and `WAHHECG/README.md`
- [x] 15. Final check against the requirements
- [x] 16. Rewrite `WAHHECG/README.md` as the project overview; add the OLED screen mock-ups (`HARDWARE/images/oled_screens`)
