import json
import re
import unicodedata
from datetime import date, datetime
from html import unescape
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo


SINA = 'https://www.sina.cn'
PROFILE = f'{SINA}/media/1746221281'
DATA = Path(__file__).resolve().parents[2] / 'data/flash-connectors.json'

# shortcut: 按已核对的新浪帖子容器提取，镜像结构变化时用实际帖子重验匹配。
POST = re.compile(r'<a class="post-link" href="(/news/detail/\d+\.html)">\s*<article class="post">(.*?)</article>', re.S)
POST_DATE = re.compile(r'<div class="time">\s*(\d{4}-\d{2}-\d{2})')
POST_TEXT = re.compile(r'<div class="post-text">(.*?)</div>', re.S)
AS_OF = re.compile(r'截至\s*(?:(\d{4})\s*年\s*)?(\d{1,2})\s*月\s*(\d{1,2})\s*日')
COUNT = r'(?:[1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*)'
NATIONAL_TOTAL = re.compile(
    rf'全国\s*(?:已\s*)?(?:累计\s*)?(?:(?:上线|建成|投运|投建|拥有|达)\s*)?'
    rf'(?:({COUNT})\s*[个把支根]\s*闪充枪|闪充枪(?:总数|数量)?\s*:?\s*({COUNT})\s*[个把支根])'
)


def cutoff_date(parts, published):
    """用发帖日期补足省略的年份，并处理一月披露上年十二月统计。"""
    year_text, month_text, day_text = parts
    year = int(year_text) if year_text else published.year
    month = int(month_text)
    if not year_text and published.month == 1 and month == 12:
        year -= 1
    return date(year, month, int(day_text))


def latest_disclosure(html, today):
    """仅从认证官方账号的原帖提取日期明确的全国闪充枪总数。"""
    posts = POST.findall(html)
    if '<span>比亚迪汽车官方微博</span>' not in html or not posts:
        raise ValueError('官方账号镜像结构异常')

    candidates = []
    for path, post in posts:
        if '<div class="uname">比亚迪汽车</div>' not in post or 'class="post-repost"' in post:
            continue
        published_match = POST_DATE.search(post)
        text_match = POST_TEXT.search(post)
        if not published_match or not text_match:
            continue
        text = unicodedata.normalize('NFKC', unescape(re.sub(r'<[^>]*>', ' ', text_match[1])))
        dates = set(AS_OF.findall(text))
        totals = {int((before or after).replace(',', '')) for before, after in NATIONAL_TOTAL.findall(text)}
        if len(dates) != 1 or len(totals) != 1:
            continue
        try:
            published = date.fromisoformat(published_match[1])
            cutoff = cutoff_date(next(iter(dates)), published)
        except ValueError:
            continue
        if cutoff <= published <= today:
            candidates.append({'count': next(iter(totals)), 'asOf': cutoff.isoformat(), 'source': SINA + path})

    if not candidates:
        return None
    latest = max(candidates, key=lambda item: item['asOf'])
    if any(item['asOf'] == latest['asOf'] and item['count'] != latest['count'] for item in candidates):
        raise ValueError('同一统计日出现不同全国总数')
    return latest


def main():
    """只有统计日向前更新时才原子写入公开快照。"""
    with urlopen(PROFILE, timeout=20) as response:
        if response.geturl() != PROFILE:
            raise ValueError('官方账号镜像发生重定向')
        html = response.read(2_000_001)
    if len(html) > 2_000_000:
        raise ValueError('官方账号镜像超过读取上限')

    latest = latest_disclosure(html.decode('utf-8'), datetime.now(ZoneInfo('Asia/Shanghai')).date())
    current = json.loads(DATA.read_text(encoding='utf-8'))
    if not latest or latest['asOf'] <= current['asOf']:
        print(f"本次未发现更新统计，保留 {current['asOf']} 的 {current['count']:,} 把。")
        return
    pending = DATA.with_suffix('.json.tmp')
    pending.write_text(json.dumps(latest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    pending.replace(DATA)
    print(f"已核对 {latest['asOf']} 的全国闪充枪统计，共 {latest['count']:,} 把。")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f'官方披露核对失败，保留上次快照。{error}') from error
