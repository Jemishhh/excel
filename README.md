# Excel Model Dashboard (MVP)

This project provides a minimal web dashboard that exposes the contents, formulas, and formula dependency graph of your Excel model (`Team Laxmi Chit Fund_Model.xlsx`). The MVP focuses on preserving linkages and surfacing how cells depend on each other so we don't miss relationships when building the interactive UI.

What's included

- `app.py` — Flask backend that loads the workbook (both formulas and cached values) and exposes JSON endpoints.
- `static/index.html`, `static/app.js` — simple frontend to browse sheets, preview cells, and detect case/IF patterns.
- `requirements.txt` — minimal dependencies.

Run locally

Open PowerShell and run:

```powershell
& "C:/Users/jemis/OneDrive/Desktop/excel this vs taht/.venv/Scripts/python.exe" -m pip install -r requirements.txt
& "C:/Users/jemis/OneDrive/Desktop/excel this vs taht/.venv/Scripts/python.exe" app.py
```

Then open `http://127.0.0.1:5000/` in your browser.

Notes and limitations

- The app reads Excel's cached (last-saved) computed values. It does not evaluate Excel formulas. Changing inputs in the workbook via the app will not automatically recalculate cached values — Excel must be used to refresh the workbook or the formulas must be reimplemented in code.
- The `detect_cases` endpoint uses heuristics to find IF(...) patterns that switch outputs by a control cell (e.g., `C5`). It surfaces candidate source formulas and the referenced cells so we can wire toggles without losing linkages.

Next steps (recommended)

1. Confirm you want the MVP workflow: browse linkages and surface candidate cells for toggles and the goal planner.
2. For dynamic toggles and the EMI planner, identify which parts must be reimplemented (we can incrementally reimplement the calculation engine in Python so toggles actually recompute outputs).
3. Add an optional chatbot integration that accepts your OpenAI API key client-side for queries against the model outputs.

If you'd like, I'll now run the server locally and open the first endpoints to verify behavior.
