#!/usr/bin/env python3
"""さくら撮影 空き日程ページの「カレンダー部分」を作り直すスクリプト。

使い方:
  python3 tools/sakura2027_schedule.py data.json ページ1.html [ページ2.html ...]

data.json の中身:
  {"sheet":  空き日程表 A2:M62 の値（[日付, 曜日, 午前, 午後, 7時, 8時, … 15時] の行のリスト。時間の列はチェックボックス）,
   "events": Googleカレンダー（2027/3/1〜4/30）の予定 [{"summary":..., "start":"ISO日時", "end":"ISO日時"}, ...],
   "updated": "2026年12月23日"}

ルール:
  - 撮影スタート時間は 7時〜15時。午前 = 7〜11時、午後 = 12〜15時。
  - カレンダーの「撮影の予定」とかぶる時間は ×。撮影の予定 = タイトルに「様」か撮影場所の名前があるもの。
  - 空き日程表で × の午前・午後は全部 ×。満枠 は全部埋まり扱いで「満枠」と表示。
  - 空き日程表の 7時〜15時 の列にチェックがある時間も ×。
  - 午前・午後それぞれ 全部空き=○ / 一部埋まり=▲ / 全部埋まり=×。▲の日はタップで時間ごとの空きが出る。
ページ内の <!--MONTHS--> 〜 <!--/MONTHS--> の間と「最終更新：」の日付だけを書き換える。
"""
import sys, json, re, datetime as dt

HOURS = list(range(7, 16))
AM = [h for h in HOURS if h < 12]
PM = [h for h in HOURS if h >= 12]
SHOOT = re.compile('様|北浅羽|元荒川|吉見|河津桜|川越|撮影')
HOL = {(3, 21), (3, 22), (4, 29)}
WD = '日月火水木金土'

def compute(sheet, events):
    booked = {(m, d): set() for m, n in ((3, 31), (4, 30)) for d in range(1, n + 1)}
    full = set()
    for e in events:
        s, t = e.get('start', ''), e.get('end', '')
        if 'T' not in s or not SHOOT.search(e.get('summary', '')):
            continue
        s, t = dt.datetime.fromisoformat(s), dt.datetime.fromisoformat(t)
        if (s.month, s.day) not in booked or s.year != 2027:
            continue
        for h in HOURS:
            hs = s.replace(hour=h, minute=0, second=0)
            if s < hs + dt.timedelta(hours=1) and t > hs:
                booked[(s.month, s.day)].add(h)
    for row in sheet:
        if not row:
            continue
        m = re.match(r'(\d+)月(\d+)日', str(row[0]))
        if not m:
            continue
        key = (int(m[1]), int(m[2]))
        if key not in booked:
            continue
        for idx, hs, tag in ((2, AM, 'am'), (3, PM, 'pm')):
            v = str(row[idx]).strip() if len(row) > idx else ''
            if v in ('×', '満枠'):
                booked[key] |= set(hs)
            if v == '満枠':
                full.add(key + (tag,))
        # E〜M列（7時〜15時）のチェック = その時間は埋まっている
        for i, h in enumerate(HOURS):
            c = row[4 + i] if len(row) > 4 + i else ''
            if c is True or str(c).strip().upper() in ('TRUE', '✓', '✔', '×'):
                booked[key].add(h)
    return booked, full

def half(booked, full, key, hs, tag):
    if key + (tag,) in full:
        return '満枠'
    b = [h for h in booked[key] if h in hs]
    if len(b) == len(hs):
        return '×'
    return '▲' if b else '○'

def slot(lbl, v):
    return f'<span class="slot">{lbl}<b class="{"sm" if v == "満枠" else ""}">{v}</b></span>'

def chips(b, hs):
    return ''.join(f'<span class="chip {"full" if h in b else "open"}">{h}時<b>{"×" if h in b else "○"}</b></span>' for h in hs)

def month(m, booked, full):
    days = 31 if m == 3 else 30
    first = (dt.date(2027, m, 1).weekday() + 1) % 7
    o = [f'<div class="mon"><h2>2027.{m:02d} <span>{m}月</span></h2><div class="grid">']
    for i, w in enumerate(WD):
        o.append(f'<div class="wd" style="color:{"#B2394F" if i == 0 else "#3A6FA8" if i == 6 else "#3E3533"}">{w}</div>')
    o += ['<div></div>'] * first
    pops = []
    for d in range(1, days + 1):
        wd = (first + d - 1) % 7
        col = '#B2394F' if wd == 0 or (m, d) in HOL else '#3A6FA8' if wd == 6 else '#3E3533'
        a = half(booked, full, (m, d), AM, 'am'); p = half(booked, full, (m, d), PM, 'pm')
        inner = f'<span class="n" style="color:{col}">{d}</span>{slot("午前", a)}{slot("午後", p)}'
        if '▲' in (a, p):
            o.append(f'<button class="day tri" popovertarget="p{m}-{d}" aria-label="{m}月{d}日の時間ごとの空き状況">{inner}</button>')
            b = booked[(m, d)]
            pops.append(f'<div class="pop" popover id="p{m}-{d}"><p class="date">{m}/{d}（{WD[wd]}）の空き状況</p>'
                        f'<div class="half"><p class="hl">午前</p><div class="chips">{chips(b, AM)}</div></div>'
                        f'<div class="half"><p class="hl">午後</p><div class="chips">{chips(b, PM)}</div></div>'
                        f'<p class="hint">○ 空きあり　× 埋まっています</p><button class="close" popovertarget="p{m}-{d}" popovertargetaction="hide">閉じる</button></div>')
        else:
            o.append(f'<div class="day">{inner}</div>')
    o.append('</div>')
    o += pops
    o.append('</div>')
    return '\n'.join(o)

def render(data):
    booked, full = compute(data.get('sheet', []), data.get('events', []))
    return '<section class="months">\n' + month(3, booked, full) + '\n' + month(4, booked, full) + '\n</section>'

def main():
    data = json.load(open(sys.argv[1], encoding='utf-8'))
    months = render(data)
    for p in sys.argv[2:]:
        s = open(p, encoding='utf-8').read()
        new = re.sub(r'<!--MONTHS-->.*?<!--/MONTHS-->', lambda _: '<!--MONTHS-->\n' + months + '\n<!--/MONTHS-->', s, count=1, flags=re.S)
        if new == s and '<!--MONTHS-->' not in s:
            sys.exit(f'{p}: <!--MONTHS--> が見つかりません')
        cal_changed = new != s
        if cal_changed and data.get('updated'):
            new = re.sub(r'最終更新：\d+年\d+月\d+日', '最終更新：' + data['updated'], new, count=1)
        open(p, 'w', encoding='utf-8').write(new)
        print(p, 'changed' if cal_changed else 'unchanged')

if __name__ == '__main__':
    main()
