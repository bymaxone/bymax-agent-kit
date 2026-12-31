# The brand kit — `.claude/video/brand.json`

One file per repository. Every film reads it, so a colour, a typeface or the
end card is decided once. `/bymax-video:video init` writes it; a film that
finds none runs `init` first.

## Where the values come from

Look in the repository before asking: design tokens and theme files for
colours and type, the asset folders for the logo and the mascot, the store
listing and the landing page copy for the name, the tagline and the link.
Then ask only for what was not found, each question with what you did find as
the suggested answer. Never invent a brand value: a field with no source is
asked or left empty, and an empty field is reported.

## Fields

```json
{
  "name": "Example App",
  "spoken_name": "Example App",
  "language": "pt-BR",
  "platforms": ["reels"],
  "format": {"width": 1080, "height": 1920, "fps": 30, "lufs": -14},
  "colours": {
    "background": ["#2e1c68", "#100a26"],
    "accent": "#ffcc70",
    "text": "#ffffff",
    "ink": "#1b1436",
    "positive": "#78e2a0",
    "negative": "#ff8a7a"
  },
  "type": {"family": "Nunito Sans", "file": "assets/fonts/NunitoSans-ExtraBold.ttf", "weight": 800},
  "logo": "assets/brand/logo.png",
  "wordmark": "assets/brand/wordmark.png",
  "top_mark": {"show": true, "progress": true},
  "mascot": {"description": "", "poses": [], "originals": "", "never_changes": ""},
  "base_style": {"guide": "", "reference_film": "", "fixed": "", "varies": ""},
  "captions": {"max_words": 2, "size": 108, "centre_y": 1150},
  "voice": {"provider": "", "model": "", "voice_id": "", "name": "", "spellings": {}},
  "end_card": {"headline": "", "line": "", "link": "", "background": "", "mascot": {"pose": "", "motion": "still"}},
  "rights": {"music": "", "third_party_logos": ""}
}
```

| Field | Meaning |
| --- | --- |
| `spoken_name` | How the name is written for a speech model so it is pronounced right. A name in another language than the narration is often spelled phonetically here. |
| `voice.spellings` | What the speech-to-text model hears for the brand name, mapped to what a caption shows. Fed to the word timing script. |
| `platforms` | `reels`, `tiktok`, `shorts`. One platform is checked against its own safe area; several against the area all of them leave clear. |
| `captions.centre_y` | 1150 sits inside every platform's safe area on 1080×1920. A film for Reels alone may go down to 1300. |
| `wordmark` | The horizontal logo: the symbol beside the name, on a transparent background, in the version that reads over a dark picture. It is the brand mark at the top of a film whose `top_mark.show` is true. |
| `top_mark` | `show`: the brand mark stays at the top of the clear band through the film. `progress`: a progress bar sits under it. Asked once in `init`; when the brand has films already, the answer is what those films do. |
| `mascot.originals` | The folder or file with the brand's own drawing of each character. Every generated still and clip of it is compared with this file (`/bymax-video:generate`, `references/picture-audit.md`). |
| `mascot.never_changes` | What identifies the character, in words: outline, colours, proportions, clothes, accessories. Read from the originals and confirmed by the user, then repeated in every prompt. |
| `base_style` | The look every film shares so viewers recognise the brand. `guide`: a file with the exact palette, type, scene, shapes and closing. `reference_film`: the approved film it was taken from. `fixed` and `varies`: what each film keeps and what it must invent. Empty until the user names a film as the standard. |
| `end_card.mascot` | The mascot of the end card: `pose` is the image, `motion` is `still` or `animated`. Decided once, so every film ends the same way. |
| `type.file` | A font file the project may ship. The render engine needs the file, not the name. |
| `voice` | The narration voice the user chose, with the provider and model it was chosen on. Empty until a film needs it. |
| `rights` | What the user said about music and third-party marks. A film checks it before using either. |

The font file, the logo and the mascot images are copied into a film's
`project/assets/` when the film is composed; the kit stores their paths
relative to the repository.

## A base style

When the user says an approved film is the look to keep, write the guide from
that film's project, not from memory: the colour values, the type, the
shapes, the line work, how the product is shown, how the film closes. List
separately what changes from film to film, starting with the central idea of
the animation, which is never repeated. Compare the film's characters with
the originals first: a film can set the scene's style and still carry a
character defect that must not become the standard. Later films start from
the guide, and their brief names the new idea and what of the guide it uses.
What `fixed` lists wins over the rule that each film takes a new wash, accent
and backdrop; that rule still governs everything `fixed` leaves out.

## Changing it

A film that needs a different look does not edit the kit: the difference goes
into that film's brief. The kit changes only when the user says the brand
changed.
