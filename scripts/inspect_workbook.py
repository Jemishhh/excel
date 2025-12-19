from openpyxl import load_workbook
from pathlib import Path

WB_PATH = Path(r"c:\Users\jemis\OneDrive\Desktop\excel this vs taht\Team Laxmi Chit Fund_Model.xlsx")

def main():
    if not WB_PATH.exists():
        print(f"Workbook not found: {WB_PATH}")
        return
    wb = load_workbook(filename=str(WB_PATH), data_only=False)
    wb_values = load_workbook(filename=str(WB_PATH), data_only=True)
    print(f"Workbook: {WB_PATH.name}\nSheets: {wb.sheetnames}\n")
    for sheetname in wb.sheetnames:
        ws = wb[sheetname]
        ws_vals = wb_values[sheetname]
        print(f"=== Sheet: {sheetname} ===")
        max_row = min(12, ws.max_row)
        max_col = min(10, ws.max_column)
        for r in range(1, max_row+1):
            row_cells = []
            for c in range(1, max_col+1):
                cell = ws.cell(row=r, column=c)
                val_cell = ws_vals.cell(row=r, column=c)
                formula = cell.value if isinstance(cell.value, str) and cell.value.startswith('=') else None
                display = formula if formula else val_cell.value
                row_cells.append(str(display))
            print('\t'.join(row_cells))
        print('\n')

if __name__ == '__main__':
    main()
