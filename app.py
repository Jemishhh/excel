from flask import Flask, jsonify, send_from_directory, request
from openpyxl import load_workbook
from pathlib import Path
import re
import json
import os

WB_PATH = Path(r"c:\Users\jemis\OneDrive\Desktop\excel this vs taht\Team Laxmi Chit Fund_Model.xlsx")

app = Flask(__name__, static_folder='static', static_url_path='/static')

# AI integrations disabled for this deployment (no external API keys)
session_key = None


def load_workbooks():
    if not WB_PATH.exists():
        raise FileNotFoundError(f"Workbook not found: {WB_PATH}")
    wb_formulas = load_workbook(filename=str(WB_PATH), data_only=False)
    wb_values = load_workbook(filename=str(WB_PATH), data_only=True)
    return wb_formulas, wb_values


SNAPSHOT_PATH = Path(__file__).parent / 'data' / 'snapshot.json'


def compute_snapshot():
    wb_f, wb_v = load_workbooks()
    snapshot = {"sheets": {}}
    for sheet in wb_v.sheetnames:
        ws = wb_v[sheet]
        sheet_map = {}
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
            for cell in row:
                if cell.value is None:
                    continue
                sheet_map[cell.coordinate] = cell.value
        snapshot['sheets'][sheet] = sheet_map
    # ensure data dir
    SNAPSHOT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(SNAPSHOT_PATH, 'w', encoding='utf-8') as f:
        json.dump(snapshot, f, default=str)
    return snapshot


def load_snapshot():
    if not SNAPSHOT_PATH.exists():
        return compute_snapshot()
    with open(SNAPSHOT_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)


CELL_REF_RE = re.compile(r"(?:(?:'([^']+)')|([A-Za-z0-9_]+))?!?(\$?[A-Za-z]{1,3}\$?\d+)|\b(\$?[A-Za-z]{1,3}\$?\d+)\b")


def extract_biography(snap):
    """Extract biography from Biography sheet"""
    bio_sheet = snap.get('sheets', {}).get('Biography', {})
    bio = {
        'name': bio_sheet.get('C3', 'N/A'),
        'age': bio_sheet.get('C4', 'N/A'),
        'dependent': bio_sheet.get('C5', 'N/A'),
        'date': str(bio_sheet.get('C6', 'N/A')),
        'annual_ctc': bio_sheet.get('C8', 0),
        'cash_in_hand': bio_sheet.get('C13', 0),
    }
    return bio


def extract_goals(snap):
    """Extract goals from Biography sheet"""
    bio_sheet = snap.get('sheets', {}).get('Biography', {})
    goals = []
    goal_rows = [5, 6, 7, 8]
    for i, row_num in enumerate(goal_rows, start=1):
        goal_id = bio_sheet.get(f'E{row_num}', None)
        particular = bio_sheet.get(f'F{row_num}', None)
        age = bio_sheet.get(f'G{row_num}', None)
        date = bio_sheet.get(f'H{row_num}', None)
        value = bio_sheet.get(f'J{row_num}', 0)
        if particular:
            goals.append({
                'id': goal_id,
                'particular': particular,
                'age': age,
                'date': str(date),
                'value': value,
            })
    return goals


def extract_income_expense(snap, case=1):
    """Extract income and expense summary by year"""
    inflow_sheet = snap.get('sheets', {}).get('Cash Inflow - Summary', {})
    outflow_sheet = snap.get('sheets', {}).get('Cash Outflow - Summary', {})
    
    income_data = []
    expense_data = []
    
    # Extract income years and totals from nominal income section (rows 9-14, columns B-F)
    for row in range(9, 15):
        year = inflow_sheet.get(f'B{row}', None)
        annual_ctc = inflow_sheet.get(f'C{row}', 0)  # Annual CTC from nominal income
        if year:
            income_data.append({
                'year': year,
                'annual_ctc': annual_ctc,
                'total': annual_ctc,  # Total is the annual CTC
            })
    
    # Extract expenses
    for row in range(7, 12):
        year = outflow_sheet.get(f'B{row}', None)
        if year:
            expense_total = 0
            for col in ['C', 'D', 'E', 'F', 'G', 'H', 'I', 'J']:
                val = outflow_sheet.get(f'{col}{row}', 0)
                if isinstance(val, (int, float)):
                    expense_total += val
            expense_data.append({
                'year': year,
                'total': expense_total,
            })
    
    return {'income': income_data, 'expense': expense_data}


def extract_commute_table(snap):
    """Extract commute analysis table with best option"""
    commute_sheet = snap.get('sheets', {}).get('Commute', {})
    
    metrics = {
        'inflation_rate': commute_sheet.get('C6', 0),
        'fuel_inflation': commute_sheet.get('C7', 0.07),
        'discount_rate': commute_sheet.get('C8', 0.0525),
        'working_days': commute_sheet.get('C9', 242),
        'relocation_prob': commute_sheet.get('C10', 0),
        'base_oneway': commute_sheet.get('C12', 10),
    }
    
    # Calculate best commute option (e-bike is lowest cost)
    best_option = {
        'type': 'E-Bike',
        'annual_cost': metrics['base_oneway'] * 2 * metrics['working_days'] * 1.2,
        'maintenance': 500,
        'carbon_footprint': 'Low',
        'health_benefit': 'High',
    }
    
    return metrics, best_option


def extract_investments(snap):
    """Extract investment base case allocation by year"""
    inv_sheet = snap.get('sheets', {}).get('Investments', {})
    
    investments = []
    yearly_data = {}
    # Rows 9-14 contain monthly data for the year, aggregate by year
    for row in range(9, 15):
        date = inv_sheet.get(f'G{row}', None)
        year = inv_sheet.get(f'H{row}', None)
        income = inv_sheet.get(f'I{row}', 0) or 0
        investable = inv_sheet.get(f'J{row}', 0) or 0
        if year:
            # Keep only first entry per year (largest investable amount)
            if year not in yearly_data:
                    yearly_data[year] = {
                        'date': str(date),
                        'income': income,
                        'investable_surplus': investable,
                    }
    
    # Create final list sorted by year
    for year in sorted(yearly_data.keys()):
            data = yearly_data[year]
            investable = data['investable_surplus']
            investments.append({
            'year': year,
            'date': data['date'],
            'income': data['income'],
                    'investable_surplus': investable,
                'allocation': {
                    'large_cap': investable * 0.4 if investable else 0,
                    'mid_cap': investable * 0.2 if investable else 0,
                    'small_cap': investable * 0.2 if investable else 0,
                    'debt': investable * 0.2 if investable else 0,
                },
            })
    
    return investments


def search_excel_data(snap, keywords):
    """Search Excel snapshot for cells matching keywords"""
    results = []
    keywords_lower = [k.lower() for k in keywords]
    
    for sheet_name, sheet_data in snap.get('sheets', {}).items():
        for coord, value in sheet_data.items():
            value_str = str(value).lower()
            for kw in keywords_lower:
                if kw in value_str:
                    results.append({
                        'sheet': sheet_name,
                        'cell': coord,
                        'value': value,
                    })
                    break
    
    return results[:20]  # return top 20 matches


@app.route('/api/sheets')
def api_sheets():
    wb_f, wb_v = load_workbooks()
    return jsonify({"sheets": wb_f.sheetnames})


@app.route('/api/sheet/<path:name>')
def api_sheet(name):
    wb_f, wb_v = load_workbooks()
    if name not in wb_f.sheetnames:
        return jsonify({"error": "sheet not found"}), 404
    ws_f = wb_f[name]
    ws_v = wb_v[name]
    cells = {}
    for row in ws_f.iter_rows(min_row=1, max_row=ws_f.max_row, min_col=1, max_col=ws_f.max_column):
        for cell in row:
            r = cell.row
            c = cell.column
            coord = cell.coordinate
            val = ws_v.cell(row=r, column=c).value
            formula = None
            if isinstance(cell.value, str) and cell.value.startswith('='):
                formula = cell.value
            if val is None and formula is None:
                continue
            cells[coord] = {"value": val, "formula": formula}
    return jsonify({"sheet": name, "cells": cells})


@app.route('/api/formula_graph')
def api_formula_graph():
    wb_f, wb_v = load_workbooks()
    graph = {}
    for sheetname in wb_f.sheetnames:
        ws = wb_f[sheetname]
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith('='):
                    src = f"{sheetname}!{cell.coordinate}"
                    formula = cell.value
                    refs = set()
                    for m in re.finditer(r"(?:'([^']+)'|([A-Za-z0-9_]+))?!?(\$?[A-Za-z]{1,3}\$?\d+)|\b(\$?[A-Za-z]{1,3}\$?\d+)\b", formula):
                        sheet_ref = m.group(1) or m.group(2)
                        cell_ref = m.group(3) or m.group(4)
                        if cell_ref:
                            if sheet_ref:
                                refs.add(f"{sheet_ref}!{cell_ref}")
                            else:
                                refs.add(f"{sheetname}!{cell_ref}")
                    graph[src] = {"formula": formula, "refs": sorted(list(refs))}
    return jsonify(graph)


@app.route('/api/snapshot')
def api_snapshot():
    snap = load_snapshot()
    return jsonify(snap)


@app.route('/api/recompute', methods=['POST'])
def api_recompute():
    snap = compute_snapshot()
    return jsonify({"status": "ok", "saved_to": str(SNAPSHOT_PATH)})


@app.route('/api/chat', methods=['POST'])
def api_chat():
    # AI/chat functionality disabled in this deployment to avoid external API dependencies.
    return jsonify({"error": "AI/chat disabled in this deployment."}), 501


@app.route('/api/cell')
def api_cell():
    sheet = request.args.get('sheet')
    cell = request.args.get('cell')
    if not sheet or not cell:
        return jsonify({"error": "provide sheet and cell query params"}), 400
    wb_f, wb_v = load_workbooks()
    if sheet not in wb_f.sheetnames:
        return jsonify({"error": "sheet not found"}), 404
    ws_f = wb_f[sheet]
    ws_v = wb_v[sheet]
    try:
        cell_f = ws_f[cell]
        cell_v = ws_v[cell]
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    formula = cell_f.value if isinstance(cell_f.value, str) and cell_f.value.startswith('=') else None
    return jsonify({"sheet": sheet, "cell": cell, "value": cell_v.value, "formula": formula})


@app.route('/api/detect_cases')
def api_detect_cases():
    wb_f, wb_v = load_workbooks()
    graph = {}
    for sheetname in wb_f.sheetnames:
        ws = wb_f[sheetname]
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith('='):
                    src = f"{sheetname}!{cell.coordinate}"
                    formula = cell.value
                    refs = set()
                    for m in re.finditer(r"(?:'([^']+)'|([A-Za-z0-9_]+))?!?(\$?[A-Za-z]{1,3}\$?\d+)|\b(\$?[A-Za-z]{1,3}\$?\d+)\b", formula):
                        sheet_ref = m.group(1) or m.group(2)
                        cell_ref = m.group(3) or m.group(4)
                        if cell_ref:
                            if sheet_ref:
                                refs.add(f"{sheet_ref}!{cell_ref}")
                            else:
                                refs.add(f"{sheetname}!{cell_ref}")
                    graph[src] = {"formula": formula, "refs": sorted(list(refs))}
    
    case_ctrls = {}
    for src, meta in graph.items():
        formula = meta['formula']
        if re.search(r"\b\$?C\$?5\b|\b\$?C\$?3\b", formula, flags=re.IGNORECASE):
            case_ctrls[src] = formula
    
    candidates = []
    for src, meta in graph.items():
        formula = meta['formula']
        m = re.search(r"IF\([^,]+C\$?5[^,]+,\s*(\$?[A-Za-z]{1,3}\$?\d+),\s*IF\([^,]+C\$?5[^,]+,\s*(\$?[A-Za-z]{1,3}\$?\d+),\s*IF\([^,]+C\$?5[^,]+,\s*(\$?[A-Za-z]{1,3}\$?\d+)", formula, flags=re.IGNORECASE)
        if m:
            candidates.append({"source": src, "case_cells": [m.group(1), m.group(2), m.group(3)], "formula": formula})
    
    return jsonify({"heuristic_ctrls": list(case_ctrls.items())[:20], "if_patterns": candidates})



@app.route('/api/biography')
def api_biography():
    snap = load_snapshot()
    bio = extract_biography(snap)
    goals = extract_goals(snap)
    return jsonify({'biography': bio, 'goals': goals})


@app.route('/api/dashboard')
def api_dashboard():
    snap = load_snapshot()
    # Always use case 1 (removed cases 2 & 3)
    case = 1
    
    bio = extract_biography(snap)
    goals = extract_goals(snap)
    ie = extract_income_expense(snap, case)
    commute_metrics, best_commute = extract_commute_table(snap)
    investments = extract_investments(snap)
    
    return jsonify({
        'biography': bio,
        'goals': goals,
        'income_expense': ie,
        'commute_metrics': commute_metrics,
        'best_commute': best_commute,
        'investments': investments,
        'case': case,
    })


@app.route('/api/investments')
def api_investments():
    snap = load_snapshot()
    investments = extract_investments(snap)
    return jsonify({'investments': investments})


@app.route('/api/commute')
def api_commute():
    snap = load_snapshot()
    metrics, best_option = extract_commute_table(snap)
    return jsonify({
        'metrics': metrics,
        'best_option': best_option,
    })


@app.route('/api/store-key', methods=['POST'])
def store_key():
    # Key storage endpoint disabled when AI integrations are turned off
    return jsonify({"status": "disabled"}), 501


@app.route('/api/google-api-key')
def get_google_api_key():
    # Return Google API key for Maps/Distance Matrix requests
    # API access disabled for public deployment; return empty key
    return jsonify({"key": ""})


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


if __name__ == '__main__':
    # Pre-compute snapshot on startup
    try:
        if not SNAPSHOT_PATH.exists():
            print("Computing initial snapshot...")
            compute_snapshot()
    except Exception as e:
        print(f"Warning: Could not pre-compute snapshot: {e}")
    # Bind to 0.0.0.0 and respect PORT env var for hosting platforms
    port = int(os.getenv('PORT', 5000))
    debug_env = os.getenv('DEBUG', 'true').lower() in ('1', 'true', 'yes')
    app.run(host='0.0.0.0', port=port, debug=debug_env)
