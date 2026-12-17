from openpyxl import load_workbook
import sys


sys.stdout.reconfigure(encoding="utf-8")


workbook = load_workbook(r"C:\MySQLData\nutitional values.xlsx", read_only=True, data_only=True)
sheet = workbook["brefast recipes"]
rows = sheet.iter_rows(values_only=True)
for index, row in enumerate(rows):
    print(index, repr(row[:3]))
    if index == 2:
        break
