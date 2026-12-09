# Platforms — which pages to open and what each one shows

Verified in December 2026 from Brazil. The platforms change these pages
often and vary them by region: read what the page in front of you shows, and
when it differs from this table, trust the page and say so in the report.

## TikTok

| Page | Address | Without a sign-in | Gives |
| --- | --- | --- | --- |
| Search by subject, videos | `https://www.tiktok.com/search/video?q=<words>` | Opens in an ordinary browser. An embedded browser tool was answered "Something went wrong"; use the user's own browser for it. | About a dozen cards a screen: link, like count on the card, caption. The best subject page there is. |
| Hashtag | `https://www.tiktok.com/tag/<tag>` | Opens anywhere. | About thirty cards: link, account, first line of the caption. No count on the card. |
| A video | `https://www.tiktok.com/@<account>/video/<id>` | Opens anywhere. | Date posted, length, likes, comments, saves, shares, the full caption. Plays are not shown here. |
| A profile | `https://www.tiktok.com/@<account>` | Header opens anywhere; the grid may stay empty in an embedded browser. | Followers and total likes. The grid, where it loads, shows plays for each video. |
| Explore | `https://www.tiktok.com/explore` | Opens anywhere. | Cards with link and like count under broad categories (Sports, Fitness & Health, Education...). It is not by subject: use it only when the subject is as broad as a category. |
| Creative Center | `https://ads.tiktok.com/business/creativecenter/` | Opens anywhere. | Trending hashtags by country and period with post and view totals. Good for choosing which hashtags to scan, not for finding videos. |

A sign-in window covers these pages after a moment. It does not stop the
reading: the text and the links behind it are still there. Do not press its
"Skip" (it leads to a birthday form) and do not fill anything in.

That window does stop the watching: it dims and covers the player, and the
embed page (`/embed/v2/<id>`) shows a "Watch now" card instead of playing.
Signed out, a TikTok video is read by its numbers and caption only; its
frames need the file or a browser signed in.

A video page prints the date as `M-D` for the current year and `YYYY-M-D`
for an earlier one, then the length as `MM:SS / MM:SS`, then likes,
comments, saves and shares in that order.

## Instagram

| Page | Address | Without a sign-in | Gives |
| --- | --- | --- | --- |
| Popular reels of a topic | `https://www.instagram.com/popular/<topic>/` | Opens anywhere, for the topics Instagram keeps a page for. A topic is one word in the style of a hashtag (`corridaderua` has a page; a narrower `tecnicadecorrida` answered "Page isn't available"). | Twelve reels a screen and more on scroll (28 after two screens): link, account, play count and caption on each card. The best subject page without a sign-in. |
| An account's reels | `https://www.instagram.com/<account>/reels/` | Opens for a public account. | Twelve reels a screen: link and the play count on each card. The account's header gives followers. |
| A reel | `https://www.instagram.com/<account>/reel/<id>/` or `/reel/<id>/` | Opens for a public account. | Caption, likes (unless the account hides them), comments, time posted. Plays are on the reels tab, not here. |
| Search by subject | `https://www.instagram.com/explore/search/keyword/?q=<words>` | Sent to the sign-in page. | Signed in: a grid of posts and reels on the subject, links without counts. |
| Hashtag | `https://www.instagram.com/explore/tags/<tag>/` | Sent to the sign-in page. | Signed in: a grid of top posts on the tag, links without counts. |
| Explore | `https://www.instagram.com/explore/` | Shows a list of popular topics, each linking to its `/popular/<topic>/` page; no videos. | Signed in: a grid chosen for that account, links without counts. It reflects what the account watches, so it is a weak source for a subject. |

So, on Instagram without a sign-in the scan has two sources. First the
popular page of the topic: try the subject's phrasings from the narrowest to
the broadest until one has a page, and mark off-subject cards, since a broad
topic holds more than the subject. Then accounts: the ones the user named and
the creators that keep appearing in the scan (most use the same handle on
both platforms); their reels tabs give links and plays. Each reel's page
gives the rest. Search and hashtag pages need the user's signed-in browser:
offer that as an extra only when the popular page does not exist or is too
broad, and say what it adds.

A sign-up window covers a profile or a reel after a moment; the text and the
links behind it are still readable. Closing it with its own X is the one
press allowed: the reel then plays and its frames can be read.

The popular page draws only the cards near the screen: scrolling removes the
ones above. Read the cards of each screen as you scroll and add them to the
sample; reading once at the bottom returns the last screen only. Fourteen
screens gave 96 cards.

A reel's page prints the date as text ("January 28" for the current year,
"July 18, 2024" for an earlier one). Use that text: the first `<time>`
element of the page can hold the time of a later edit.

## Counts as the page prints them

A page prints counts in the browser's language: `32.6K`, `2.7M`, `9,188` in
English; `15,8 mil`, `1,2 mi`, `9.188` in Portuguese. Record the count as
printed; `video-trends.py` converts it. On a card of an Instagram reels tab
or a popular page the number is plays; on a TikTok search card it is likes. Never put one in
the other's field.

## Which measure the ranking uses

The script compares every video on plays when every measured video has
them, and on likes otherwise. A sample that mixes platforms therefore ranks
on likes. To rank Instagram on plays, run Instagram as its own sample.
