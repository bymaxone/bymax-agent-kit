# Claims — what a script may say, and what it has to show

A film that sells is advertising, and advertising answers for what it says.
This file is the working rules of this kit, written from the sources at the
end, read in December 2026. It is not legal advice, the platforms change
their policies often, and the law differs by country: before an ad runs, the
user reads the live policy of the platform it runs on, and asks a lawyer
when a claim touches health, money or a person's body.

## The claims list

Every script file carries a `claims` list, and `video-script.py check`
refuses a script that says a figure with no sourced claim behind it.

| Field | Holds |
| --- | --- |
| `says` | the claim as the script words it, figure included |
| `source` | where it comes from: a document, a measurement, a page with its date, the user's statement with the date they made it. A count of the film's own items ("three mistakes") is sourced to the script |
| `kind` | `testimonial` or `guarantee` when it is one |
| `permission` | for a testimonial: who agreed, how and when |

A claim the user cannot source is cut. Softer wording of the same claim
("may", "up to", "many users") is still the claim.

## People who recommend the product

- A testimonial is the real experience of a real person who used the
  product. An invented customer, an invented review, a quote nobody said or
  a composite of several people is not written, mocked up or generated,
  whatever the request (`/bymax-video:video`, "What you never do"). In the
  United States a rule of the Federal Trade Commission in force since
  21 October 2024 bans creating or buying fake reviews and testimonials,
  including ones attributed to people who do not exist.
- When the person was paid, given the product, employed by the brand or
  related to it, the film says so. The Commission's Endorsement Guides, as
  revised in 2023, ask for a disclosure that is hard to miss and in the same
  form as the claim: in a video, on screen or spoken, not only in the
  caption and not behind "more". Plain words ("ad", "paid partnership",
  "gifted by …") over vague tags. A platform's own partnership label helps
  and may not be enough alone.
- A result that most buyers do not get is shown with what most buyers get,
  or not shown.
- An actor in an obviously staged scene is not a testimonial. An actor
  presented as a customer is.
- In Brazil, the consumer code requires advertising to be recognisable as
  advertising and puts the proof of what it says on the advertiser, and the
  advertising self-regulation council asks influencer content to be marked
  at once, with the platform's partnership tool or an explicit
  "#publicidade" or "#publi" at the start. Both were read through
  commentary and press coverage, not from the primary texts.

## Generated people and voices

- A generated presenter speaks as an announcer. It never reports an
  experience it cannot have had: that is a testimonial nobody gave.
- The film carries a label that the person is generated, on screen while
  the person speaks, and the user turns on the platform's own disclosure
  for generated content when it has one. Meta labels ads made with its
  generative tools and says it detects others; TikTok's ad tool has a
  disclosure setting. Whether a label is mandatory for a given ad is the
  platform's current policy: read it.
- No likeness or voice of a real person without that person's agreement
  (`/bymax-video:video`, "What you never do").

## Subjects the platforms restrict

Read in December 2026; each is a reason to open the live policy:

- **Bodies and health.** Meta shows a before and after of weight loss as
  an example of what it does not accept, and bars unrealistic health claims.
  TikTok bars exaggerated or guaranteed weight claims and, with limited
  exceptions, before and after comparisons.
- **The viewer's own traits.** A Meta ad may not state or imply something
  personal about the person watching (their health, their finances, their
  identity). A call-out names a situation, not a condition.
- **Money.** An income or return claim needs what is typical beside it, or
  it is not made.
- **Urgency.** A countdown, a limited number or a price that ends is shown
  only when it is real (law 4 of the skill).

## Rights over a creator's footage

Using a creator's post as an ad needs that creator's authorisation on the
platform (Meta's partnership ads, TikTok's Spark Ads, which works from a
code the creator generates and expires). Those cover that post on that
platform. Running the footage elsewhere, cutting it, or keeping it after
the term is a matter for the contract: the brief records what the user says
they hold.

## Sources

Read in December 2026.

- Federal Trade Commission: the rule on consumer reviews and testimonials
  (16 CFR Part 465) and its questions and answers; "FTC's Endorsement
  Guides: What People Are Asking" (ftc.gov).
- Meta: advertising standards on health and wellness and on personal health
  and appearance (transparency.meta.com); its note on labelling ads made
  with generative tools (about.fb.com); partnership ads (developers.facebook.com).
- TikTok: ad policies on misleading content and on weight management,
  creative best practices, Spark Ads (ads.tiktok.com).
- Brazil: Lei 8.078/1990, arts. 36 to 38, through legal commentary; the
  CONAR guide on advertising by influencers, through press coverage.
