from pathlib import Path
from openpyxl import load_workbook
import json


ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = Path(r"C:\MySQLData\nutitional values.xlsx")


def main():
    print("WORKBOOK", WORKBOOK)
    workbook = load_workbook(WORKBOOK, read_only=True, data_only=True)
    for sheet in workbook.worksheets:
        rows = sheet.iter_rows(values_only=True)
        header = next(rows, None)
        count = sum(1 for _ in rows)
        print(json.dumps({
            "sheet": sheet.title,
            "records": count,
            "columns": list(header or []),
        }, ensure_ascii=False))

    for path in [
        ROOT / "datasets" / "indian_recipes_100.json",
        ROOT / "datasets" / "indian_recipes_master_100.json",
    ]:
        data = json.loads(path.read_text(encoding="utf-8"))
        count = len(data)
        print(json.dumps({"source": str(path), "records": count}, ensure_ascii=False))


if __name__ == "__main__":
    main()
