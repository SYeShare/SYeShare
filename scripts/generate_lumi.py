#!/usr/bin/env python3
"""Original Lumi vector artwork and daily greeting; no external dependencies."""
import argparse
from base64 import b64encode
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
THEMES = {
    "dark": dict(bg="#111326", end="#202842", panel="#191d34", line="#685b96", ink="#f3edff", soft="#b9b3dc", accent="#72e5ef", star="#cbbdff", horizon="#363259"),
    "light": dict(bg="#faf5ff", end="#e4efff", panel="#fffaff", line="#b9a5d8", ink="#35284f", soft="#68577f", accent="#087d95", star="#8876bc", horizon="#ded5f0"),
}
GREETINGS = [
    ("Good to see you, traveler!", "今日はどんな世界を作ろう？"),
    ("A little progress is still progress.", "今日も一歩ずつ。"),
    ("May your builds be green.", "エラーに負けないでね。"),
    ("Ready for another coding adventure?", "新しい冒険へ、行こう。"),
    ("Take a break, then keep creating.", "ひと休みして、また作ろう。"),
    ("Every line opens a new world.", "コードの先に、夢がある。"),
    ("Welcome to our digital atelier.", "おかえり、旅人さん。"),
    ("Stay curious. Keep imagining.", "好奇心を忘れずに。"),
]

def greeting_for(day):
    # Deterministic pseudorandom daily selection, not per-visit JavaScript.
    return GREETINGS[int.from_bytes(sha256(day.isoformat().encode()).digest()[:4], "big") % len(GREETINGS)]

def character_defs():
    return '''<linearGradient id="hair" x2=".8" y2="1"><stop stop-color="#fff9ff"/><stop offset=".44" stop-color="#e1d9fc"/><stop offset="1" stop-color="#8f81c4"/></linearGradient>
<linearGradient id="hairShadow" x2="0" y2="1"><stop stop-color="#b6a7e3"/><stop offset="1" stop-color="#65558e"/></linearGradient>
<linearGradient id="skin" x2=".2" y2="1"><stop stop-color="#fff0eb"/><stop offset="1" stop-color="#f5c8ce"/></linearGradient>
<linearGradient id="jacket" x2=".8" y2="1"><stop stop-color="#53436e"/><stop offset="1" stop-color="#22253e"/></linearGradient>
<linearGradient id="iris" x2="0" y2="1"><stop stop-color="#3b305d"/><stop offset=".45" stop-color="#8563cf"/><stop offset="1" stop-color="#9deef2"/></linearGradient>
<linearGradient id="trim"><stop stop-color="#b89afa"/><stop offset="1" stop-color="#70e3e9"/></linearGradient>
<radialGradient id="cheek"><stop stop-color="#ec9bb7" stop-opacity=".65"/><stop offset="1" stop-color="#ec9bb7" stop-opacity="0"/></radialGradient>'''

def character(animated=True):
    drift = '<animateTransform attributeName="transform" type="translate" values="0 0;0 -2.8;0 0" dur="5.4s" repeatCount="indefinite"/>' if animated else ""
    blink = '<animateTransform attributeName="transform" type="scale" values="1 1;1 1;1 .04;1 1;1 1" keyTimes="0;.85;.88;.91;1" dur="6.7s" repeatCount="indefinite"/>' if animated else ""
    eye = lambda x: f'''<g transform="translate({x} 112)"><g>{blink}
<path d="M-15 -5Q-6 -13 5 -10Q13 -8 15 -3Q12 16 1 17Q-12 16 -15 -5Z" fill="#fff7fb" stroke="#5b416a" stroke-width="1.2"/>
<ellipse cx="1" cy="3" rx="9.2" ry="12.4" fill="url(#iris)"/>
<ellipse cx="1" cy="1" rx="4.5" ry="7" fill="#46335f"/>
<path d="M-6 10Q1 15 7 9" fill="none" stroke="#d2ffff" stroke-width="1.1"/>
<circle cx="-3.7" cy="-4.2" r="3.7" fill="white"/><circle cx="5.8" cy="6" r="1.6" fill="#f1faff"/>
<path d="M-17 -3Q-9 -13 4 -11Q12 -10 17 -4L14 -1Q6 -8 -2 -8Q-11 -8 -14 0Z" fill="#493653"/>
<path d="M-17 -3L-21 -7M-14 -6L-17 -10" stroke="#493653" stroke-width="2" stroke-linecap="round"/>
</g></g>'''
    return f'''<g stroke-linejoin="round" stroke-linecap="round">
<g>{drift}
<!-- flowing back hair, individual locks -->
<path d="M42 109Q16 59 52 26Q80 1 124 9Q174 2 207 38Q231 64 214 125L231 212Q213 231 190 217L164 224L66 224L33 213Q50 160 42 109Z" fill="url(#hairShadow)" stroke="#56456f" stroke-width="2"/>
<path d="M57 43Q17 82 53 132Q61 161 37 213Q61 211 77 188L84 68Z" fill="url(#hair)" stroke="#8d78b4" stroke-width="1.2"/>
<path d="M196 45Q230 77 207 137Q202 170 228 212Q203 211 187 188L178 64Z" fill="url(#hair)" stroke="#8d78b4" stroke-width="1.2"/>
<path d="M53 139Q58 177 47 200M206 140Q199 177 217 202" fill="none" stroke="#eee5ff" stroke-width="2" opacity=".65"/>
<!-- torso and uniform -->
<path d="M96 164L94 179Q55 182 42 207L29 260H224L211 207Q196 182 157 179L155 162Z" fill="url(#jacket)" stroke="#403654" stroke-width="2"/>
<path d="M96 169L93 184L124 203L159 183L154 169Z" fill="url(#skin)" stroke="#996d87" stroke-width="1.2"/>
<path d="M92 181L124 203L105 223L73 191ZM158 181L124 203L144 223L177 191Z" fill="#eee7ff" stroke="#776494" stroke-width="1.2"/>
<path d="M124 202L115 216L124 241L135 216Z" fill="#a48ad7" stroke="#645282" stroke-width="1.2"/>
<path d="M54 206L43 257M199 206L212 257M76 191L106 237M176 191L144 237" fill="none" stroke="url(#trim)" stroke-width="2"/>
<rect x="170" y="230" width="25" height="12" rx="3" fill="#201f36" stroke="#9c8bce"/><path d="M175 236H190" stroke="#76e3eb" stroke-width="1.5"/>
<!-- ears and face -->
<path d="M68 100Q53 92 56 112Q59 130 75 130M183 100Q200 92 198 113Q194 130 180 130" fill="url(#skin)" stroke="#ba879b" stroke-width="1.3"/>
<path d="M70 64Q83 38 126 38Q166 37 183 65L184 117Q180 148 151 166Q126 180 102 166Q72 150 69 119Z" fill="url(#skin)" stroke="#a97e96" stroke-width="1.7"/>
<ellipse cx="86" cy="137" rx="16" ry="9" fill="url(#cheek)"/><ellipse cx="168" cy="137" rx="16" ry="9" fill="url(#cheek)"/>
<path d="M85 98Q94 93 104 97M149 97Q158 93 169 98" fill="none" stroke="#80628f" stroke-width="1.4"/>
{eye(98)}{eye(156)}
<path d="M126 120L123 130L128 131" fill="none" stroke="#d59cae" stroke-width="1.1"/>
<path d="M118 145Q126 150 135 144Q127 155 118 145Z" fill="#b66e8a"/><path d="M123 149L131 148" stroke="#f8c8d4" stroke-width=".9"/>
<!-- layered bangs -->
<path d="M62 105Q39 79 52 49Q62 22 99 17Q136 3 172 23Q207 41 195 104L176 80L167 54Q153 91 128 104L134 72Q117 91 94 100L102 67Q85 93 69 109Z" fill="url(#hair)" stroke="#8a76aa" stroke-width="1.6"/>
<path d="M99 27Q68 41 65 76M122 20Q109 47 102 67M144 24Q146 48 134 72M166 31Q179 47 180 70" fill="none" stroke="#a999d1" stroke-width="1.2"/>
<path d="M78 34Q96 20 118 22M147 21Q168 25 180 40M57 55Q55 68 60 82" fill="none" stroke="#fff" opacity=".8" stroke-width="2.6"/>
<path d="M69 92Q62 123 70 160Q78 185 65 210Q87 197 91 175L83 140L84 99Z" fill="url(#hair)" stroke="#8a76aa" stroke-width="1.3"/>
<path d="M184 92Q192 123 185 157Q175 187 193 211Q168 196 165 173L173 139L173 99Z" fill="url(#hair)" stroke="#8a76aa" stroke-width="1.3"/>
<path d="M75 110Q71 151 83 176M181 111Q184 151 173 177" fill="none" stroke="#f6eeff" stroke-width="1.7"/>
<!-- headset and star clips -->
<path d="M55 103V76Q56 20 126 17Q194 19 198 76V104" fill="none" stroke="#302b49" stroke-width="8.5"/>
<path d="M57 77Q59 24 126 23Q192 25 196 77" fill="none" stroke="url(#trim)" stroke-width="2.5"/>
<path d="M53 91Q44 91 44 104V125Q44 136 55 137L65 134V94ZM199 91Q209 91 209 104V125Q209 136 198 137L188 134V94Z" fill="#40365c" stroke="#a98ce8" stroke-width="1.7"/>
<path d="M51 102V126M202 102V126" stroke="#75e8ed" stroke-width="3"/>
<path d="M201 133Q195 146 174 147" fill="none" stroke="#443a60" stroke-width="2.6"/><circle cx="173" cy="147" r="2.5" fill="#79e5eb"/>
<path d="M82 55L85 62L93 64L87 69L88 77L82 73L75 77L76 69L70 64L78 62Z" fill="#89edf1" stroke="#6e83ac" stroke-width="1"/>
<path d="M91 55L99 50M94 59L102 54" stroke="#f3d9ff" stroke-width="2"/>
</g></g>'''

def stars(t):
    rows=[]
    for i in range(48):
        x=19+(i*137)%862
        y=16+(i*71)%258
        rows.append(f'<circle cx="{x}" cy="{y}" r="{1.6 if i%5==0 else .8}" fill="{t["star"]}" opacity=".3"><animate attributeName="opacity" values=".13;.65;.13" dur="{3+i%5}s" begin="{-i*.31:.2f}s" repeatCount="indefinite"/></circle>')
    for i,(x,y) in enumerate([(650,15),(820,39),(365,12)]):
        rows.append(f'<g opacity="0"><path d="M{x} {y}l-46 23" stroke="{t["accent"]}" stroke-width="1.8" stroke-linecap="round"/><circle cx="{x-46}" cy="{y+23}" r="2" fill="{t["accent"]}"/><animateTransform attributeName="transform" type="translate" values="0 0;-210 105;-210 105" keyTimes="0;.24;1" dur="12s" begin="{-i*4}s" repeatCount="indefinite"/><animate attributeName="opacity" values="0;.8;0;0" keyTimes="0;.07;.24;1" dur="12s" begin="{-i*4}s" repeatCount="indefinite"/></g>')
    return "".join(rows)

def banner(theme):
    portrait = b64encode((ROOT / 'assets/lumi/vocal.jpg').read_bytes()).decode('ascii')
    t=THEMES[theme]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="316" viewBox="0 0 900 316" role="img" aria-labelledby="title desc">
<title id="title">SYeShare — Lumi's Digital Atelier</title><desc id="desc">Original turquoise-haired virtual singer, meteor shower, and developer terminal.</desc>
<defs>{character_defs()}<linearGradient id="bg" x2="1" y2="1"><stop stop-color="{t["bg"]}"/><stop offset="1" stop-color="{t["end"]}"/></linearGradient>
<pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" fill="none" stroke="{t["line"]}" opacity=".12"/></pattern>
<clipPath id="frame"><rect width="900" height="316" rx="18"/></clipPath>
<clipPath id="typing"><rect x="48" y="185" width="455" height="30"><animate attributeName="width" values="455;455;0;455;455" keyTimes="0;.40;.44;.85;1" dur="12s" repeatCount="indefinite"/></rect></clipPath>
</defs>
<g clip-path="url(#frame)"><rect width="900" height="316" fill="url(#bg)"/><rect width="900" height="316" fill="url(#grid)"/>
{stars(t)}
<path d="M0 265H900M0 275H900" stroke="{t["horizon"]}" opacity=".7"/>
<circle cx="709" cy="147" r="128" fill="{t["panel"]}" stroke="{t["line"]}" stroke-width="1.2"/>
<circle cx="709" cy="147" r="117" fill="none" stroke="{t["accent"]}" stroke-dasharray="3 9" opacity=".6"/>
<circle cx="709" cy="147" r="105" fill="none" stroke="{t["line"]}" opacity=".55"/>
<clipPath id="portrait"><circle cx="709" cy="147" r="117"/></clipPath>
<image x="592" y="30" width="234" height="234" preserveAspectRatio="xMidYMid slice" clip-path="url(#portrait)" href="data:image/jpeg;base64,{portrait}"/>
<rect x="595" y="270" width="224" height="29" rx="8" fill="{t["panel"]}" stroke="{t["line"]}"/>
<text x="707" y="289" text-anchor="middle" font-family="Consolas,monospace" font-size="12" letter-spacing="2" fill="{t["accent"]}">LUMI // CODE COMPANION</text>
<g font-family="Consolas,monospace">
<text x="48" y="52" fill="{t["accent"]}" font-size="13" letter-spacing="3">DIGITAL ATELIER / 03</text>
<text x="45" y="116" fill="{t["ink"]}" font-size="58" font-weight="700">SYeShare</text>
<rect x="49" y="133" width="368" height="3" rx="1.5" fill="url(#trim)"/>
<text x="48" y="163" fill="{t["soft"]}" font-size="19">C++ / Qt / Python / Vision</text>
<text x="48" y="207" fill="{t["accent"]}" font-size="15" clip-path="url(#typing)">&gt; building worlds, one line at a time.</text>
<rect x="49" y="226" width="7" height="14" rx="1" fill="{t["accent"]}"><animate attributeName="opacity" values="1;1;0;0;1" dur="1.2s" repeatCount="indefinite"/></rect>
<text x="65" y="237" fill="{t["soft"]}" font-size="13">HELLO, TRAVELER.</text>
<text x="48" y="289" fill="{t["soft"]}" font-size="11" letter-spacing="2">CODE × IMAGINATION</text>
</g></g><rect x="8" y="8" width="884" height="300" rx="13" fill="none" stroke="{t["line"]}" opacity=".65"/>
</svg>'''

def avatar():
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512" role="img"><title>Lumi — original avatar</title>
<defs>{character_defs()}<linearGradient id="avbg" x2="1" y2="1"><stop stop-color="#261e40"/><stop offset="1" stop-color="#233a4f"/></linearGradient><clipPath id="avatarclip"><circle cx="256" cy="256" r="244"/></clipPath></defs>
<rect width="512" height="512" rx="90" fill="url(#avbg)"/><circle cx="256" cy="256" r="241" fill="#2d274a" stroke="#a78bfa" stroke-width="3"/><circle cx="256" cy="256" r="229" fill="none" stroke="#72e5ef" stroke-dasharray="6 14"/>
<g clip-path="url(#avatarclip)"><g transform="translate(13 5) scale(1.92)">{character(False)}</g></g>
</svg>'''

def greeting_svg(theme, day):
    t=THEMES[theme]
    en,jp=greeting_for(day)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="900" height="98" viewBox="0 0 900 98" role="img"><title>Lumi's daily message: {escape(en)}</title>
<rect width="900" height="98" rx="14" fill="{t["panel"]}"/><rect x="5" y="5" width="890" height="88" rx="10" fill="none" stroke="{t["line"]}"/>
<g font-family="Consolas,monospace"><text x="26" y="31" font-size="13" letter-spacing="2" fill="{t["accent"]}">LUMI / DAILY MESSAGE</text>
<text x="26" y="59" font-size="19" fill="{t["ink"]}">{escape(en)}</text></g>
<text x="26" y="80" font-size="12" font-family="'Noto Sans CJK JP','Yu Gothic',sans-serif" fill="{t["soft"]}">{escape(jp)}</text>
<path d="M850 28l6 13 14 2-10 10 2 14-12-7-12 7 2-14-10-10 14-2Z" fill="{t["accent"]}" opacity=".8"><animate attributeName="opacity" values=".5;1;.5" dur="3s" repeatCount="indefinite"/></path></svg>'''

def write(path, content):
    ET.fromstring(content)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + "\n", encoding="utf-8", newline="\n")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--daily-only", action="store_true")
    parser.add_argument("--date", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    parser.add_argument("--root", type=Path, default=ROOT)
    args=parser.parse_args()
    for theme in THEMES:
        if not args.daily_only:
            write(args.root / "assets" / "lumi" / f"banner-{theme}.svg", banner(theme))
        write(args.root / "assets" / "generated" / f"greeting-{theme}.svg", greeting_svg(theme,args.date))
    if not args.daily_only:
        write(args.root / "assets" / "lumi" / "avatar.svg", avatar())
    print("Lumi assets generated for", args.date.isoformat())

if __name__ == "__main__":
    main()
