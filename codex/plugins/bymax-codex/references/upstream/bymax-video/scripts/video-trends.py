#!/usr/bin/env python3
"""Rank a sample of videos on a subject and say, in numbers, why each one stands out.

Layer: plugin helper script of /bymax-video:trends (research of what performs).
The agent records what each page showed in a sample file; this script decides which
videos to open and which make the shortlist, so the choice is arithmetic and not
taste. `candidates` lists the videos to open next, highest card count first. `rank`
compares the videos whose own page was opened (the ones with a `posted` date) on the
signals in LABELS. A video's score is the mean of its
percentile on the signals it has. With no page opened yet, `rank` compares the card
counts alone and says so. Counts are accepted as the page prints them, in English
or Portuguese ("32.6K", "15,8 mil", "9,188"), and so is the posted date ("4-28",
"July 18, 2024", "18 de julho de 2024"). A sample too small to compare is
reported as thin.

Usage: video-trends.py candidates <sample.json> [--count 30] [--per-account 3]
       video-trends.py rank <sample.json> --out <ranked.json>
                       [--top 10] [--floor 30] [--per-account 2]

sample.json: {"subject": "...", "read_on": "2026-12-09", "videos": [{"link": "...",
  "platform": "tiktok", "account": "...", "posted": "2026-04-28", "plays": null,
  "likes": "32.6K", "comments": 183, "saves": 3408, "shares": 1844,
  "followers": "368.2K", "on_subject": true}]}
"""
import argparse
import datetime
import json
import pathlib
import re
import statistics
import sys

UNITS = {'K': 1_000, 'MIL': 1_000, 'M': 1_000_000, 'MI': 1_000_000, 'B': 1_000_000_000, 'BI': 1_000_000_000}
SHOWN = re.compile(r'^([\d.,]+)\s*([A-Z]*)$')
STRONG = 0.75
DATES = (
    re.compile(r'(?:(?P<year>\d{4})-)?(?P<month>\d{1,2})-(?P<day>\d{1,2})'),
    re.compile(r'(?P<month>[^\W\d]+)\.? (?P<day>\d{1,2})(?:, (?P<year>\d{4}))?'),
    re.compile(r'(?P<day>\d{1,2}) de (?P<month>[^\W\d]+)\.?(?: de (?P<year>\d{4}))?'),
)
MONTHS = {name: index for index, names in enumerate(
    ('jan', 'feb fev', 'mar', 'apr abr', 'may mai', 'jun', 'jul', 'aug ago', 'sep set', 'oct out', 'nov', 'dec dez'),
    start=1) for name in names.split()}
LABELS = {
    'lift': '{base} {value:.1f}x the sample median',
    'per_follower': '{base} per follower {value:.2f}, sample median {median:.2f}',
    'per_day': '{value:,.0f} {base} a day since it was posted, sample median {median:,.0f}',
    'likes_rate': 'liked by {value:.1%} of those who played it, sample median {median:.1%}',
    'shares_rate': 'shared by {value:.1%} of those who liked it, sample median {median:.1%}',
    'saves_rate': 'saved by {value:.1%} of those who liked it, sample median {median:.1%}',
}


def count(shown):
    """A number as a page prints it ("32.6K", "15,8 mil", "9,188", 140) as an int; None when missing or hidden.

    With a unit the separator is a decimal mark; without one it groups thousands, in either language.
    """
    if shown is None or isinstance(shown, bool):
        return None
    if isinstance(shown, (int, float)):
        return int(shown)
    parts = SHOWN.match(str(shown).strip().upper())
    if not parts or (parts.group(2) and parts.group(2) not in UNITS):
        return None
    digits, unit = parts.groups()
    try:
        if unit:
            return round(float(digits.replace(',', '.')) * UNITS[unit])
        return int(digits.replace(',', '').replace('.', ''))
    except ValueError:
        return None


def base_name(videos):
    """Plays when every counted video shows them; likes otherwise, so all are compared on one measure."""
    return 'plays' if videos and all(count(video.get('plays')) for video in videos) else 'likes'


def posted_on(text, read_on):
    """The day a video was posted, from the text its page printed.

    Accepts the ISO form, TikTok's month-day and year-month-day, and Instagram's month name
    with a day, in English or Portuguese. A date printed without a year is in the year the
    page was read. Anything else raises ValueError.
    """
    text = str(text).strip()
    for pattern in DATES:
        found = pattern.fullmatch(text)
        if found:
            parts = found.groupdict()
            month = int(parts['month']) if parts['month'].isdigit() else MONTHS.get(parts['month'].lower()[:3])
            if month is None:
                break
            return datetime.date(int(parts['year'] or read_on.year), month, int(parts['day']))
    raise ValueError(f'not a date a page prints: {text!r}')


def signals(video, base, median, read_on):
    """The signals this video has, each a plain number; a signal with a missing input is left out."""
    reach = count(video.get(base))
    found = {'lift': reach / median} if median else {}
    followers = count(video.get('followers'))
    if followers:
        found['per_follower'] = reach / followers
    if video.get('posted'):
        try:
            days = (read_on - posted_on(video['posted'], read_on)).days
        except ValueError as problem:
            raise ValueError(f"{video.get('link')}: {problem}") from None
        found['per_day'] = reach / max(days, 1)
    likes = count(video.get('likes'))
    if base == 'plays' and likes:
        found['likes_rate'] = likes / reach
    for name in ('shares', 'saves'):
        value = count(video.get(name))
        if likes and value is not None:
            found[f'{name}_rate'] = value / likes
    return found


def percentile(value, values):
    """The share of the sample at or below this value."""
    return sum(1 for other in values if other <= value) / len(values)


def reasons(found, ranks, medians, base):
    """One sentence for each signal on which the video is in the top quarter of the sample."""
    return [LABELS[name].format(base=base, value=found[name], median=medians[name])
            for name in LABELS if name in found and ranks[name] >= STRONG]


def rank(sample, top, floor, per_account):
    """The whole report: how big the sample is, the ranking, and the shortlist with its reasons."""
    videos = sample.get('videos', [])
    read_on = datetime.date.fromisoformat(sample['read_on'])
    subject = [video for video in videos if video.get('on_subject', True)]
    counted = [video for video in subject if count(video.get('likes')) or count(video.get('plays'))]
    opened = [video for video in counted if video.get('posted')]
    base = base_name(opened or counted)
    measured = [video for video in (opened or counted) if count(video.get(base))]
    median = statistics.median(count(video[base]) for video in measured) if measured else 0
    found = [signals(video, base, median, read_on) for video in measured]
    columns = {name: [row[name] for row in found if name in row] for name in LABELS}
    medians = {name: statistics.median(values) for name, values in columns.items() if values}
    rows = []
    for video, row in zip(measured, found):
        ranks = {name: percentile(value, columns[name]) for name, value in row.items()}
        rows.append({'link': video['link'], 'account': video.get('account'), 'platform': video.get('platform'),
                     base: count(video[base]), 'score': round(statistics.mean(ranks.values()), 3),
                     'reasons': reasons(row, ranks, medians, base)})
    rows.sort(key=lambda row: (-row['score'], row['link']))
    shortlist, taken = [], {}
    for row in rows:
        if len(shortlist) < top and taken.get(row['account'], 0) < per_account:
            taken[row['account']] = taken.get(row['account'], 0) + 1
            shortlist.append(row['link'])
    for row in rows:
        row['shortlisted'] = row['link'] in shortlist
    return {
        'subject': sample.get('subject'), 'read_on': sample['read_on'], 'compared_on': base,
        'ranked_on': 'pages' if opened else 'cards',
        'sample': {'scanned': len(videos), 'on_subject': len(subject), 'measured': len(measured),
                   'accounts': len({video.get('account') for video in measured}), 'floor': floor,
                   'verdict': 'thin' if len(measured) < floor else 'enough'},
        'median': median, 'ranking': rows,
    }


def candidates(sample, wanted, per_account):
    """The videos to open next: on subject, not opened yet, highest card count first, a few an account."""
    waiting = [video for video in sample.get('videos', [])
               if video.get('on_subject', True) and not video.get('posted')]
    waiting.sort(key=lambda video: -(count(video.get('plays')) or count(video.get('likes')) or 0))
    picked, taken = [], {}
    for video in waiting:
        if len(picked) < wanted and taken.get(video.get('account'), 0) < per_account:
            taken[video.get('account')] = taken.get(video.get('account'), 0) + 1
            picked.append(video['link'])
    return picked


def main(argv=None):
    """Write the ranked report and print the size of the sample and the shortlist."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    opening = commands.add_parser('candidates')
    opening.add_argument('sample')
    opening.add_argument('--count', type=int, default=30)
    opening.add_argument('--per-account', type=int, default=3)
    ranking = commands.add_parser('rank')
    ranking.add_argument('sample')
    ranking.add_argument('--out', required=True)
    ranking.add_argument('--top', type=int, default=10)
    ranking.add_argument('--floor', type=int, default=30)
    ranking.add_argument('--per-account', type=int, default=2)
    args = parser.parse_args(argv)
    if args.command == 'candidates':
        print('\n'.join(candidates(json.loads(pathlib.Path(args.sample).read_text()), args.count, args.per_account)))
        return 0
    try:
        report = rank(json.loads(pathlib.Path(args.sample).read_text()), args.top, args.floor, args.per_account)
    except ValueError as problem:
        print(f'the sample cannot be ranked: {problem}', file=sys.stderr)
        return 2
    pathlib.Path(args.out).write_text(json.dumps(report, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps({**report['sample'], 'compared_on': report['compared_on'], 'ranked_on': report['ranked_on']}))
    for row in report['ranking']:
        if row['shortlisted']:
            print(f"{row['score']:.2f}  {row['link']}  {'; '.join(row['reasons']) or 'no signal in the top quarter'}")
    return 1 if report['sample']['verdict'] == 'thin' else 0


if __name__ == '__main__':
    sys.exit(main())
