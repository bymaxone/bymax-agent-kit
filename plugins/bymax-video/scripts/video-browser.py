#!/usr/bin/env python3
"""Read pages of a video platform in the user's own signed-in browser, on macOS.

Layer: plugin helper script of /bymax-video:trends (research of what performs).
Some of what Instagram and TikTok show needs a signed-in visitor. The user
signs in themselves, in their own browser; this script then asks that browser,
through AppleScript, to open a page in a new tab and hand back what the page shows.
It is a reader with a closed set of moves: it opens only the platforms listed in
HOSTS, never a sign-in, message or settings path; it runs only the fixed
snippets in SNIPPETS; it never reads a cookie, storage or a field, and never clicks. It acts only on a tab
whose id it is given, which the caller takes from `open`.

Reading the page needs the browser's own switch "Allow JavaScript from Apple Events"
(View > Developer), which the user turns on and may turn off afterwards; without it
a snippet move answers `javascript_off`. macOS asks the user once whether this
app may control the browser.

Usage: video-browser.py list
       video-browser.py open <url> --browser "<name>"
       video-browser.py state --browser "<name>" --tab <id>
       video-browser.py read --browser "<name>" --tab <id> [--chars 6000]
       video-browser.py links --browser "<name>" --tab <id>
       video-browser.py scroll --browser "<name>" --tab <id>
       video-browser.py close --browser "<name>" --tab <id>
"""
import argparse
import json
import pathlib
import platform
import subprocess
import sys
import urllib.parse

BROWSERS = ('Brave Browser', 'Google Chrome', 'Microsoft Edge', 'Vivaldi', 'Chromium')
HOSTS = ('instagram.com', 'tiktok.com', 'youtube.com')
CLOSED = ('/accounts', '/login', '/signup', '/direct', '/messages', '/settings', '/setting', '/challenge',
          '/oauth', '/password', '/upload', '/tiktokstudio')
SNIPPETS = {
    'read': 'document.body.innerText.slice(0, {chars})',
    'links': ("JSON.stringify(Array.from(document.querySelectorAll('a[href]'))"
              ".filter(function (a) { return /\\/(reel|p|video|shorts)\\/[^\\/]+/.test(a.pathname); })"
              ".map(function (a) { return [a.href, a.innerText.trim().slice(0, 200)]; }))"),
    'scroll': 'window.scrollBy(0, Math.round(window.innerHeight * 0.9)); String(window.scrollY)',
}
WALLS = ('/accounts/login', '/login', '/signup')
CHALLENGES = ('/challenge', '/captcha', '/verify')
CHALLENGE_WORDS = ('confirm it', 'suspicious', 'unusual activity', 'try again later', 'verify to continue',
                   'atividade incomum', 'tente novamente mais tarde', 'confirme que')
EACH_TAB = '''on run argv
  set wanted to item 1 of argv
  tell application "{app}"
    repeat with w in windows
      repeat with t in tabs of w
        if ((id of t) as text) is wanted then
          {action}
        end if
      end repeat
    end repeat
  end tell
  error "tab not found"
end run'''
OPEN = '''on run argv
  tell application "{app}"
    if (count of windows) is 0 then make new window
    set created to make new tab at end of tabs of front window with properties {{URL:item 1 of argv}}
    return (id of created) as text
  end tell
end run'''
ACTIONS = {
    'state': 'return (URL of t) & linefeed & (title of t) & linefeed & ((loading of t) as text)',
    'javascript': 'return (execute t javascript (item 2 of argv)) as text',
    'close': 'close t\n          return "closed"',
}


def allowed(url):
    """Whether this address is a page of a listed platform outside its sign-in, message and settings areas."""
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or '').lower()
    on_platform = any(host == site or host.endswith('.' + site) for site in HOSTS)
    path = parts.path.lower()
    return parts.scheme == 'https' and on_platform and not any(path.startswith(area) for area in CLOSED)


def script(kind, browser):
    """The AppleScript for one move, with the browser's name taken from the fixed list only."""
    if browser not in BROWSERS:
        raise ValueError(f'unsupported browser: {browser}')
    if kind == 'open':
        return OPEN.format(app=browser)
    return EACH_TAB.format(app=browser, action=ACTIONS[kind])


def condition(url, text=''):
    """What stands between the reader and the page: nothing, a sign-in wall, or a challenge to stop at."""
    path = urllib.parse.urlsplit(url).path.lower()
    lowered = text.lower()
    if any(mark in path for mark in CHALLENGES) or any(word in lowered for word in CHALLENGE_WORDS):
        return 'challenge'
    if any(path.startswith(wall) for wall in WALLS):
        return 'signed_out'
    return 'open'


def video_links(raw):
    """The links to videos a page handed back, first seen first, each with the text its card shows."""
    seen = {}
    for link, label in json.loads(raw or '[]'):
        clean = link.split('?')[0].split('#')[0]
        if allowed(clean) and clean not in seen:
            seen[clean] = ' '.join(label.split())
    return [{'link': link, 'card': label} for link, label in seen.items()]


def installed(folders=('/Applications', str(pathlib.Path.home() / 'Applications'))):
    """The supported browsers present on this machine."""
    return [name for name in BROWSERS if any((pathlib.Path(folder) / f'{name}.app').exists() for folder in folders)]


def ask(browser, kind, arguments, runner):
    """Run one move in the browser; the answer and whether it worked."""
    done = runner(['osascript', '-e', script(kind, browser), *arguments], capture_output=True, text=True,
                  timeout=60, check=False)
    return done.returncode == 0, (done.stdout if done.returncode == 0 else done.stderr).strip()


def explained(message):
    """A browser's refusal, as the state the caller acts on."""
    lowered = message.lower()
    if 'javascript' in lowered and 'apple events' in lowered:
        return 'javascript_off'
    if '-1743' in message or 'not authorized' in lowered or 'not allowed' in lowered:
        return 'automation_denied'
    if 'tab not found' in lowered:
        return 'tab_gone'
    return 'failed'


def main(argv=None, runner=subprocess.run, system=platform.system):
    """Carry out one move and print its result as JSON; exit 1 when the browser did not answer it."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('list')
    opening = commands.add_parser('open')
    opening.add_argument('url')
    opening.add_argument('--browser', required=True)
    for name in ('state', 'read', 'links', 'scroll', 'close'):
        move = commands.add_parser(name)
        move.add_argument('--browser', required=True)
        move.add_argument('--tab', required=True, type=int)
        if name == 'read':
            move.add_argument('--chars', type=int, default=6000)
    args = parser.parse_args(argv)
    if system() != 'Darwin':
        print(json.dumps({'ok': False, 'state': 'unsupported', 'detail': 'AppleScript exists on macOS only'}))
        return 1
    if args.command == 'list':
        print(json.dumps({'ok': True, 'browsers': installed()}))
        return 0
    if args.command == 'open':
        if not allowed(args.url):
            print(json.dumps({'ok': False, 'state': 'refused', 'detail': 'not a readable page of a listed platform'}))
            return 1
        worked, answer = ask(args.browser, 'open', [args.url], runner)
        print(json.dumps({'ok': worked, 'tab': int(answer)} if worked
                         else {'ok': False, 'state': explained(answer), 'detail': answer}))
        return 0 if worked else 1
    tab = str(args.tab)
    worked, answer = ask(args.browser, 'close' if args.command == 'close' else 'state', [tab], runner)
    if not worked:
        print(json.dumps({'ok': False, 'state': explained(answer), 'detail': answer}))
        return 1
    if args.command == 'close':
        print(json.dumps({'ok': True, 'state': 'closed'}))
        return 0
    url, title, loading = (answer.split('\n') + ['', ''])[:3]
    report = {'ok': True, 'url': url, 'title': title, 'loading': loading == 'true', 'state': condition(url)}
    if args.command != 'state' and report['state'] == 'open' and not allowed(url):
        report['state'] = 'elsewhere'
    if args.command != 'state' and report['state'] == 'open':
        snippet = SNIPPETS[args.command].replace('{chars}', str(getattr(args, 'chars', 0)))
        worked, answer = ask(args.browser, 'javascript', [tab, snippet], runner)
        if not worked:
            print(json.dumps({'ok': False, 'state': explained(answer), 'detail': answer}))
            return 1
        if args.command == 'links':
            report['videos'] = video_links(answer)
        elif args.command == 'read':
            report.update(text=answer, state=condition(url, answer))
        else:
            report['scrolled_to'] = answer
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
