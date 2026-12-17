PY = PYTHONPATH=. python3
.PHONY: setup test e1 study e2 e2b e3 e3v2 e3exact e4 e5 report api web user audit e6 e7 e8 e9 e10 e11 e12 e13 printkit printtest
setup:        ; pip install --break-system-packages -r requirements.txt
e9:           ; $(PY) -m eval.e9_wording
e10:          ; $(PY) -m eval.e10_layered
e11:          ; $(PY) -m eval.e11_automatic
e12:          ; $(PY) -m eval.e12_recovery
e13:          ; $(PY) -m eval.e13_advanced
test:         ; $(PY) -m pytest -q tests
e1:           ; $(PY) -m eval.e1_visibility
study:        ; $(PY) -m eval.reader_study generate
e2:           ; $(PY) -m eval.e2_identification && $(PY) -m eval.e2_identification analyse
e3:           ; $(PY) -m eval.e3_partial && $(PY) -m eval.e3_partial analyse
e4:           ; $(PY) -m eval.e4_languages && $(PY) -m eval.e4_languages analyse
e2b:          ; $(PY) -m eval.e2b_printer && $(PY) -m eval.e2b_printer analyse
e5:           ; $(PY) -m eval.e5_attacks && $(PY) -m eval.e5_attacks analyse && $(PY) -m eval.e5_rotation_v2 && $(PY) -m eval.e5_rotation_v2 analyse
e3v2:         ; $(PY) -m eval.e3_partial --v2 && $(PY) -m eval.e3_partial analyse --v2
e3exact:      ; $(PY) -m eval.e3_exact && $(PY) -m eval.e3_exact analyse
e6:           ; $(PY) -m eval.e6_false_match && $(PY) -m eval.e6_false_match analyse
api:          ; $(PY) -m uvicorn api.main:app --port 8000
printkit:     ; $(PY) -m eval.print_test pack
printtest:    ; $(PY) -m eval.print_test run
e7:           ; $(PY) -m eval.e7_extensions && $(PY) -m eval.e7_extensions analyse
e8:           ; $(PY) -m eval.e8_dense && $(PY) -m eval.e8_dense analyse
user:         ; $(PY) -m api.auth add $(NAME) --role $(ROLE)
audit:        ; $(PY) -m api.audit verify
web:          ; cd web && npm install && npm run dev
report:       ; $(PY) docs/build_report.py
