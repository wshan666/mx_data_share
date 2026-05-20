import re
with open(r'<LOCAL_MX_DATA_PATH>\index.html', 'r', encoding='utf-8') as f:
    c = f.read()

m = re.search(r'<script>(.*?)</script>', c, re.DOTALL)
if m:
    s = m.group(1)
    print(f'Script length: {len(s)} chars')
    print('--- HEAD ---')
    print(s[:2000])
    print('\n...\n')
    print('--- TAIL ---')
    print(s[-1000:])


