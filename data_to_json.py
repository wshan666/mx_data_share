import csv, json, sys
sys.stdout.reconfigure(encoding='utf-8')

stocks = []
with open(r'<LOCAL_MX_DATA_PATH>\chip_monitor_latest.csv', 'r', encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        stocks.append({
            'code': row['浠ｇ爜'],
            'name': row['鍚嶇О'],
            'price': float(row['鏈€鏂颁环(鍏?']) if row['鏈€鏂颁环(鍏?'] else 0,
            'chg': float(row['娑ㄨ穼骞?%)']) if row['娑ㄨ穼骞?%)'] else 0,
            'profit': row['鑾峰埄鐩?%)'] if row['鑾峰埄鐩?%)'] else '--',
            'turnover': row['鎹㈡墜鐜?%)'] if row['鎹㈡墜鐜?%)'] else '--',
        })

with open(r'<LOCAL_MX_DATA_PATH>\stock_data.json', 'w', encoding='utf-8') as f:
    json.dump(stocks, f, ensure_ascii=False)

print(f'OK: {len(stocks)} stocks saved')


