#!/usr/bin/env python3
"""Okaeshi news collector.
Runs on GitHub Actions every few hours. Reads public RSS feeds about travel in Japan,
keeps only items useful to Thai travellers, tags each with a category, and writes news.json.
Only headlines, source names, dates and links are stored — never article text."""
import json, re, time, urllib.request, urllib.parse, html, os, sys
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'news.json')
KEEP_DAYS = 21
MAX_ITEMS = 120
UA = 'Mozilla/5.0 (compatible; OkaeshiNewsBot/1.0; +https://okaeshi.github.io)'

def gnews(q, lang):
    if lang == 'th':
        return 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q + ' when:14d', 'hl': 'th', 'gl': 'TH', 'ceid': 'TH:th'})
    return 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q + ' when:14d', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'})

# (url, language, needs_travel_filter)
FEEDS = [
    (gnews('คืนภาษี ญี่ปุ่น', 'th'), 'th', True),
    (gnews('ญี่ปุ่น ขึ้นราคา นักท่องเที่ยว', 'th'), 'th', True),
    (gnews('เที่ยวญี่ปุ่น', 'th'), 'th', True),
    (gnews('ญี่ปุ่น นักท่องเที่ยว', 'th'), 'th', True),
    (gnews('ญี่ปุ่น ปิดปรับปรุง', 'th'), 'th', True),
    (gnews('Japan tax-free shopping tourists', 'en'), 'en', True),
    (gnews('Japan tourist attraction closed renovation', 'en'), 'en', True),
    (gnews('Japan travel tourists new rules', 'en'), 'en', True),
    (gnews('Japan visa JESTA tourists', 'en'), 'en', True),
    ('https://japantoday.com/feed', 'en', True),
    ('https://soranews24.com/feed/', 'en', True),
    ('https://travel.gaijinpot.com/feed/', 'en', False),  # all travel: kept as 'tips'
    ('https://www.tokyoweekender.com/feed/', 'en', True),
    ('https://www.japantimes.co.jp/feed/', 'en', True),
]

TRAVEL = re.compile(r'touris|travel|visitor|sightsee|tax[- ]?free|tax refund|airport|airline|flight|shinkansen|\bJR\b|rail pass|hotel|ryokan|onsen|museum|castle|temple|shrine|festival|cherry blossom|sakura|autumn leaves|illumination|theme park|disney|universal studios|\bUSJ\b|closed|closure|renovat|reopen|visa|immigration|JESTA|Visit Japan Web|ท่องเที่ยว|เที่ยว|คืนภาษี|สนามบิน|เที่ยวบิน|สายการบิน|รถไฟ|ชินคันเซ็น|วีซ่า|ตม\.|ซากุระ|ใบไม้เปลี่ยนสี|เทศกาล|ปิดปรับปรุง|ปิดให้บริการ|โรงแรม|ออนเซ็น|ช้อป', re.I)
JAPAN = re.compile(r'japan|tokyo|osaka|kyoto|hokkaido|sapporo|okinawa|fukuoka|nagoya|nara|kobe|hiroshima|fuji|ญี่ปุ่น|โตเกียว|โอซาก้า|เกียวโต|ฮอกไกโด|ซัปโปโร|โอกินาว่า|ฟุกุโอกะ|นาโกย่า|ฟูจิ', re.I)
BLOCK = re.compile(r'\b(murder|killed|stabbing|arrested|sentenced|crime|nuclear|nuke|crypto|USDC|porn|sex|baseball|sumo results|stock|nikkei|yen falls|bond yield|election|lawmaker|diet session)\b|ฆาตกรรม|จับกุม|หวย|ดวง|เลือกตั้ง|หุ้น|เสียชีวิต|ดราม่า|ไลฟ์|ดนตรีพาเที่ยว|ผลัก|โฮจิมินห์|เกาหลี|แต่งงาน|พรีเวดดิ้ง|ดารา|ควง|แฟน|ลวนลาม|ทริปพิสูจน์รัก', re.I)

TIPS = re.compile(r'tourists?\b|travell?ers?\b|visitors?\b|travel(ling)? to japan|trip to japan|นักท่องเที่ยว|เที่ยวญี่ปุ่น|ไปญี่ปุ่น|ทริปญี่ปุ่น', re.I)

CATS = [
    ('tax', r'tax[- ]?free|tax refund|consumption tax|duty[- ]free|免税|คืนภาษี|ภาษีมูลค่าเพิ่ม|ปลอดภาษี'),
    ('closed', r'clos(ed|ure|ing)|renovat|suspend|shut|reopen|ปิดปรับปรุง|ปิดให้บริการ|ปิดชั่วคราว|ปิดถาวร|งดให้บริการ|เปิดใหม่'),
    ('entry', r'visa|immigration|JESTA|Visit Japan Web|passport|customs|entry (rule|requirement|form)|departure tax|วีซ่า|ตม\.|ตรวจคนเข้าเมือง|เข้าเมือง|ศุลกากร|ของต้องห้าม|โดนปรับ|เก็บภาษี|พาสปอร์ต|หนังสือเดินทาง|ภาษีขาออก'),
    ('transport', r'train|rail|JR\b|shinkansen|subway|metro\b|\bbus(es)?\b|airport|airline|flight|taxi|rail pass|รถไฟ|ชินคันเซ็น|สนามบิน|เที่ยวบิน|สายการบิน|รถบัส|แท็กซี่|ตั๋ว'),
    ('alert', r'earthquake|typhoon|tsunami|heavy snow|heavy rain|heatwave|heat stroke|warning|evacuat|volcan|bear|แผ่นดินไหว|ไต้ฝุ่น|สึนามิ|หิมะตกหนัก|ฝนตกหนัก|คลื่นความร้อน|เตือนภัย|ภูเขาไฟ|หมี'),
    ('season', r'cherry blossom|sakura|autumn leaves|koyo|festival|illumination|fireworks|snow festival|ซากุระ|ใบไม้เปลี่ยนสี|เทศกาล|ไฟประดับ|ดอกไม้ไฟ'),
    ('price', r'\bprices?\b|\bfees?\b|\bfares?\b|\bcosts?\b|price hike|accommodation tax|lodging tax|ราคา|ค่าธรรมเนียม|ขึ้นค่า|ขึ้นราคา|ค่าเข้า|ภาษีที่พัก'),
]

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/rss+xml, application/xml, text/xml'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            err = e
            time.sleep(3 * (attempt + 1))
    print('  ! failed', url[:90], err, file=sys.stderr)
    return None

def clean(t):
    t = html.unescape(re.sub(r'<[^>]+>', '', t or '')).strip()
    return re.sub(r'\s+', ' ', t)

def parse(raw, lang, filt, feed_url):
    out = []
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return out
    for it in root.iter('item'):
        title = clean(it.findtext('title'))
        link = (it.findtext('link') or '').strip()
        if not title or not link.startswith('http'):
            continue
        src_el = it.find('source')
        source = clean(src_el.text) if src_el is not None and src_el.text else ''
        if 'news.google.com' in feed_url and ' - ' in title:
            t2, s2 = title.rsplit(' - ', 1)
            if len(s2) < 60:
                title, source = t2.strip(), source or s2.strip()
        if source.startswith('http'):
            source = urllib.parse.urlparse(source).netloc or source
        source = re.sub(r'^www\.', '', source)
        if source.lower() in ('facebook', 'youtube', 'tiktok', 'instagram', 'x', 'threads', 'pantip'):
            continue  # social posts, not news
        if not source:
            source = re.sub(r'^www\.', '', urllib.parse.urlparse(feed_url).netloc)
        try:
            dt = parsedate_to_datetime(it.findtext('pubDate')).astimezone(timezone.utc)
        except Exception:
            dt = datetime.now(timezone.utc)
        hay = title  # judge by headline only: Google descriptions just repeat it, and bodies drift off-topic
        if BLOCK.search(title):
            continue
        if filt and not (TRAVEL.search(hay) and JAPAN.search(hay)):
            continue
        cat = 'other'
        for k, rx in CATS:
            if re.search(rx, hay, re.I):
                cat = k
                break
        if cat == 'other':
            if 'gaijinpot' in feed_url or (JAPAN.search(hay) and TIPS.search(hay)):
                cat = 'tips'
            else:
                continue
        out.append({'t': title[:220], 'u': link, 's': source[:60], 'd': dt.strftime('%Y-%m-%dT%H:%M:%SZ'), 'c': cat, 'l': lang})
    return out

def key(title):
    return re.sub(r'[\W_]+', '', title.lower())[:70]

def main():
    old = []
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding='utf-8')).get('items', [])
        except Exception:
            old = []
    fresh, ok = [], 0
    for url, lang, filt in FEEDS:
        raw = fetch(url)
        if raw:
            ok += 1
            got = parse(raw, lang, filt, url)
            print(f'  {len(got):3d} from {url[:80]}')
            fresh += got
        time.sleep(1.5)
    if ok == 0:
        print('No feed reachable; keeping old news.json'); return
    cutoff = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    seen, items = set(), []
    for it in sorted(fresh + old, key=lambda x: x['d'], reverse=True):
        k = key(it['t'])
        if k in seen: continue
        try:
            if datetime.strptime(it['d'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc) < cutoff: continue
        except Exception: continue
        seen.add(k); items.append(it)
    items = items[:MAX_ITEMS]
    data = {'updated': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'items': items}
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print(f'Wrote {len(items)} items ({ok}/{len(FEEDS)} feeds ok)')

if __name__ == '__main__':
    main()
