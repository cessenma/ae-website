#!/usr/bin/env python3
"""
Topic-vocabulary pages — Wave 2 of the capture portfolio.

Eight small pools (英文月份 3.74, 國家英文 3.21, 英文數字 5.04, 顏色英文 1.28,
職業英文 1.23, 星期英文 1.21, 水果英文 1.19, 身體部位英文 0.49) share one page
shape, so they share one template. Combined they are the largest reachable block
on the demand map — bigger than any single pool except TOEIC.

Running order follows the page that actually holds #1 for 英文月份: the lookup table
comes FIRST (it is what the reader came for), then the confusions people really type,
then depth, an adjacent topic, usage rules, FAQ, offer. Pages are generated, so the
word lists live in tools/data/vocab_topics.json — never hand-edit the HTML.

Usage:  python3 tools/build_vocab_topic_pages.py [slug ...]
        then tools/build_chart_images.py and tools/build_word_audio.py
"""
import os, re, json, html, sys

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = json.load(open(os.path.join(SITE, "tools/data/vocab_topics.json"), encoding="utf-8"))
SHELL = os.path.join(SITE, "kk-phonetic-chart/index.html")
ORIGIN = "https://americanenglish.com.tw"

def tbl(rows, heads, spec=False, m3=False):
    h = "".join(f"<th>{x}</th>" for x in heads)
    if not spec:
        body = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>"
                       for r in rows)
        return f'<div class="compare reveal"><table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table></div>'
    # spec pages (2026-10-16): the first cell is a row head (bold navy, like the hand-built
    # pages), and a 3-column table turns into two on phones: column 2 is hidden and shown as a
    # muted line under column 1 (.m3), because three columns at 375 px wrapped 快樂的、開心的
    # into four lines. build_chart_images drops the .m3 copy, so the chart keeps three columns.
    e = lambda c: html.escape(str(c))
    def row(r):
        if m3 and len(r) == 3:
            return (f'<tr><th>{e(r[0])}<span class="m3">{e(r[1])}</span></th>'
                    f'<td class="m3c">{e(r[1])}</td><td>{e(r[2])}</td></tr>')
        return f"<tr><th>{e(r[0])}</th>" + "".join(f"<td>{e(c)}</td>" for c in r[1:]) + "</tr>"
    cls = "compare spec" + (" m3t" if m3 and len(heads) == 3 else "")
    return (f'<div class="{cls} reveal"><table><thead><tr>{h}</tr></thead>'
            f'<tbody>{"".join(row(r) for r in rows)}</tbody></table></div>')

def grouped(groups, heads, **kw):
    out = []
    for name, rows in groups:
        out.append(f'<h3>{html.escape(name)}</h3>')
        out.append(tbl([list(r) for r in rows], heads, **kw))
    return "\n".join(out)

def sec(title, inner, soft=False):
    return (f'<section class="section{" bg-soft" if soft else ""}"><div class="wrap">'
            f'<div class="center stack reveal"><h2>{title}</h2></div>{inner}</div></section>')

def prose(*ps):
    return '<div class="prose reveal">' + "".join(f"<p>{p}</p>" for p in ps) + "</div>"

def faq(items):
    # The site's FAQ shape is h3.faq-h > button.faq-q, and .faq-a wraps its text in <p>.
    # seo_build.py's faq_ld() selects .faq-q, so a bare <h3> yields no FAQPage schema and
    # no accordion — this markup is not cosmetic.
    inner = "".join(
        f'<div class="faq-item"><h3 class="faq-h">'
        f'<button class="faq-q" aria-expanded="false">{q}<span class="pm"></span></button>'
        f'</h3><div class="faq-a"><p>{a}</p></div></div>' for q, a in items)
    return f'<div class="faq">{inner}</div>'

def cta(line, h2="單字背起來了，用得出來嗎？", btns=None):
    # bg-blue is the site's closing-CTA convention and the anchor route_blocks.py
    # inserts its "what next" section before — without it the page gets no route block.
    # btns = [(label, href, class), …] replaces the booking button (spec "cta_btns"; the
    # research series asks parents to ask on LINE and download, with no 試聽 wording).
    if btns:
        ext = lambda h: ' target="_blank" rel="noopener"' if h.startswith("http") else ""
        b = "".join(f'<a class="{c}" href="{h}"{ext(h)}>{t}</a>' for t, h, c in btns)
        b = f'<div class="btn-row" style="display:flex;flex-wrap:wrap;gap:10px;justify-content:center">{b}</div>'
    else:
        b = '<a class="btn btn-primary" href="/line/">加 LINE 預約試聽</a>'
    return ('<section class="section bg-blue"><div class="wrap"><div class="center stack reveal">'
            f'<h2>{h2}</h2><p class="body">{line}</p>{b}</div></div></section>')

N  = DATA["numbers"]; M = DATA["months"]; D = DATA["days"]

# 2026-11-10 (plan D2, "lookup passages"): one short literal-match answer per month / day, each under
# its own H3 with a stable id (#jun, #wed) — people type 「jun 是幾月」「wed 是星期幾」, and the page
# only had the twelve answers run together in one paragraph. Each links to that word's pronunciation page.
MONTH_NOTES = [
    ("jan", "Jan", "一年的第一個月，名字來自羅馬的門神 Janus（開始之神）。", "Winter vacation starts in late January.", "寒假在一月底開始。"),
    ("feb", "Feb", "閏年才有 29 天，下一個閏年是 2028 年。拼字最常漏掉第一個 r：Feb-ru-ary。", "Valentine's Day is on February 14.", "情人節在二月十四日。"),
    ("mar", "Mar", "和五月 May 都是 M 開頭：三月縮寫成 Mar.，五月 May 不縮寫。", "Spring starts in March.", "春天從三月開始。"),
    ("apr", "Apr", "Apr. 和 Aug.（八月）都是 A 開頭，看第二個字母：p 是四月、u 是八月。", "Children's Day is on April 4.", "兒童節在四月四日。"),
    ("may", "May", "只有三個字母，所以沒有縮寫、也不加句點。小寫的 may 是「可能」，當月份一定大寫。", "Mother's Day is in May.", "母親節在五月。"),
    ("jun", "Jun", "和七月 Jul. 只差最後一個字母：<strong>n 是六月、l 是七月</strong>。", "The second semester ends in June.", "下學期在六月結束。"),
    ("jul", "Jul", "名字來自凱撒 Julius Caesar。重音在後面：ju-LY。", "Summer vacation starts in July.", "暑假在七月開始。"),
    ("aug", "Aug", "名字來自羅馬皇帝奧古斯都 Augustus。", "Father's Day in Taiwan is on August 8.", "台灣的父親節在八月八日。"),
    ("sep", "Sep", "Sep. 和 Sept. 兩種縮寫都對：Sept. 是傳統寫法，美國新聞也用它；Sep. 和其他月份一樣是三個字母，月曆、表單和電腦系統多半用它。", "The new school year starts in September.", "新學年在九月開始。"),
    ("oct", "Oct", "Oct- 在拉丁文是「八」（octopus 八隻腳），因為古羅馬曆從三月算起，十月原本是第八個月。", "Halloween is on October 31.", "萬聖節在十月三十一日。"),
    ("nov", "Nov", "Nov- 在拉丁文是「九」，和十月同樣差了兩位。", "Thanksgiving in the US is in November.", "美國的感恩節在十一月。"),
    ("dec", "Dec", "Dec- 在拉丁文是「十」（decade 是十年）。", "Christmas is on December 25.", "聖誕節在十二月二十五日。"),
]

def month_chips():
    # 11-10 audit (SXO): the 12 answers at a glance, before the table — each chip jumps to its passage
    chips = "".join(f'<a href="#{aid}">{"May" if en == "May" else abbr.split("／")[0]}＝{zh}</a>'
                    for (aid, *_), (en, zh, abbr, _) in zip(MONTH_NOTES, M))
    return f'<nav class="m-chips reveal" aria-label="1-12 月縮寫">{chips}</nav>'

def month_passages():
    out = []
    for (aid, ab, note, ex, ex_zh), (en, zh, abbr, days) in zip(MONTH_NOTES, M):
        short = "" if en == "May" else f"{abbr} 是 {en} 的縮寫，"
        out.append(f'<h3 id="{aid}">{ab} 是幾月？{en}＝{zh}</h3>'
                   f'<p>{short}就是<strong>{zh}</strong>，有 {days} 天。{note}'
                   f'例句：<em>{ex}</em>（{ex_zh}）<a href="/pronunciation/{en.lower()}/">{en} 怎麼唸</a></p>')
    return '<div class="prose reveal">' + "".join(out) + "</div>"

# 2026-11-12 (CTR plan batch 1): 「12英文」「13英文」「30英文」… were split between this page and
# /ordinal-numbers-english/ (37K impressions a month, both at position 8-9) and Google mostly picked
# the ordinal page. One literal answer per most-searched number, under its own H3 (#n12), puts the
# cardinal answer here, where it belongs. Ordinal forms are given too, so this page answers both.
NUM_NOTES = [
    (11, "eleventh", "11th", "11 和 12 是唯二不用 -teen 結尾的「十幾」，要單獨記。"),
    (12, "twelfth", "12th", "序數 twelfth 是 ve 變 f 再加 th，最常拼錯。一打（a dozen）也是 12 個。"),
    (13, "thirteenth", "13th", "重音在後面：thir-TEEN。和 30 thirty 只差在重音，聽力考試最愛考。"),
    (14, "fourteenth", "14th", "four 加 teen，保留 u；但 40 forty 沒有 u。"),
    (15, "fifteenth", "15th", "不是 fiveteen：five 在這裡變成 fif-。"),
    (17, "seventeenth", "17th", "seventeen 一共有 4 個 e（s-e-v-e-n-t-e-e-n）。"),
    (18, "eighteenth", "18th", "只有一個 t：eight 加 een，不是 eightteen。"),
    (19, "nineteenth", "19th", "nine 的 e 保留：nineteen。"),
    (20, "twentieth", "20th", "重音在前面：TWEN-ty。序數把 y 換成 ie 再加 th。"),
    (25, "twenty-fifth", "25th", "21 到 99 的兩位數中間要加連字號：twenty-five。"),
    (30, "thirtieth", "30th", "重音在前面：THIR-ty，美式口語的尾音聽起來像 thir-dee。"),
    (40, "fortieth", "40th", "沒有 u！不是 fourty，這是最常見的數字拼字錯誤。"),
    (50, "fiftieth", "50th", "five 變成 fif-，和 15 fifteen 一樣。"),
    (100, "one hundredth", "100th", "也可以說 a hundred；hundred 前面有數字時不加 s：two hundred。"),
]

def number_chips():
    by = {int(r["extra"]): r for r in N}
    chips = "".join(f'<a href="#n{n}">{n}＝{by[n]["en"]}</a>' for n, *_ in NUM_NOTES)
    return f'<nav class="m-chips reveal" aria-label="常被查的數字英文">{chips}</nav>'

def number_passages():
    by = {int(r["extra"]): r for r in N}
    pron = {"eleven", "twelve", "thirteen", "fourteen", "fifteen", "seventeen", "eighteen", "nineteen",
            "twenty", "thirty", "forty", "fifty", "hundred"}
    out = []
    for n, ordw, abbr, note in NUM_NOTES:
        en, zh = by[n]["en"], by[n]["zh"]
        w = en.split()[-1]
        link = f'<a href="/pronunciation/{w}/">{w} 怎麼唸</a>' if w in pron else ""
        out.append(f'<h3 id="n{n}">{n} 的英文：{en}</h3>'
                   f'<p>{n}（{zh}）的英文是 <strong>{en}</strong>；第{zh}是 <strong>{ordw}</strong>，縮寫 {abbr}。{note}{link}</p>')
    return '<div class="prose reveal">' + "".join(out) + "</div>"

# 2026-11-12 (CTR plan batch 3): three quarters of the colours page's impressions are single-colour
# searches (藍色英文 2,456, 棕色英文 1,832, 紫色英文 1,364 … at position 8-11), and the page above us
# (english.cool, 144 rows) shows every colour as a swatch. Swatches beside each colour, quick-answer
# chips, and one short literal answer per most-searched colour (#c-blue …) with its shades.
COLOR_HEX = {
    "red": "#FF0000", "orange": "#FFA500", "yellow": "#FFFF00", "green": "#008000", "blue": "#0000FF",
    "purple": "#800080", "pink": "#FFC0CB", "brown": "#964B00", "black": "#000000", "white": "#FFFFFF",
    "gray／grey": "#808080", "gold": "#FFD700", "silver": "#C0C0C0",
    "light blue": "#ADD8E6", "dark blue": "#00008B", "navy": "#000080", "sky blue": "#87CEEB",
    "baby blue": "#89CFF0", "light green": "#90EE90", "dark green": "#006400", "olive": "#808000",
    "lime": "#32CD32", "mint": "#98FF98", "beige": "#F5F5DC", "cream": "#FFFDD0", "ivory": "#FFFFF0",
    "charcoal": "#36454F", "scarlet": "#FF2400", "crimson": "#DC143C", "maroon": "#800000",
    "burgundy": "#800020", "coral": "#FF7F50", "salmon": "#FA8072", "rose": "#FF007F",
    "magenta": "#FF00FF", "lavender": "#B57EDC", "violet": "#8F00FF", "lilac": "#C8A2C8",
    "plum": "#8E4585", "indigo": "#4B0082", "amber": "#FFBF00", "mustard": "#FFDB58",
    "lemon": "#FFF44F", "peach": "#FFE5B4", "apricot": "#FBCEB1", "tan": "#D2B48C",
    "chocolate": "#7B3F00", "coffee": "#6F4E37", "chestnut": "#954535", "copper": "#B87333",
    "bronze": "#CD7F32", "turquoise": "#40E0D0", "teal": "#008080", "cyan": "#00FFFF",
    "aqua": "#00FFFF", "emerald": "#50C878", "jade": "#00A86B", "forest green": "#228B22",
    "khaki": "#C3B091", "pearl": "#EAE0C8",
    "transparent": "repeating-conic-gradient(#ddd 0 25%,#fff 0 50%) 50%/8px 8px",
    "colourful": "conic-gradient(#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00)",
}
SWATCH_CSS = ('<style>.sw{display:inline-block;width:15px;height:15px;border-radius:4px;margin-right:9px;'
              'vertical-align:-2px;border:1px solid rgba(26,39,82,.22)}</style>')

def color_grouped():
    e = lambda c: html.escape(str(c))
    out = [SWATCH_CSS]
    for name, rows in DATA["colors"]:
        body = "".join(f'<tr><td><span class="sw" style="background:{COLOR_HEX[w]}" aria-hidden="true"></span>{e(w)}</td>'
                       f'<td>{e(z)}</td></tr>' for w, z in rows)
        out.append(f'<h3>{e(name)}</h3>')
        out.append(f'<div class="compare reveal"><table><thead><tr><th>英文</th><th>中文</th></tr></thead>'
                   f'<tbody>{body}</tbody></table></div>')
    return "\n".join(out)

# (anchor, chip label, H3, answer, pronunciation word)
COLOR_NOTES = [
    ("c-blue", "藍色＝blue", "藍色英文：blue",
     "藍色的英文是 <strong>blue</strong>。深藍色是 dark blue，更深的海軍藍是 navy；淺藍色是 light blue，天空的藍是 sky blue，很淡的嬰兒藍是 baby blue。藍綠色可以說 teal 或 turquoise，青色是 cyan，水藍色是 aqua。", "blue"),
    ("c-brown", "棕色、咖啡色＝brown", "棕色、咖啡色英文：brown",
     "棕色和咖啡色在英文都是 <strong>brown</strong>。深一點的巧克力色是 chocolate，咖啡色系還有 coffee（咖啡色）和 chestnut（栗子色）；淺一點的黃褐色是 tan，米色是 beige。", "brown"),
    ("c-purple", "紫色＝purple", "紫色英文：purple",
     "紫色的英文是 <strong>purple</strong>。偏藍的紫是 violet（紫羅蘭色），淡紫色有 lavender（薰衣草紫）和 lilac（丁香紫），深一點的是 plum（李子紫），靛色是 indigo。", "purple"),
    ("c-red", "紅色＝red", "紅色英文：red",
     "紅色的英文是 <strong>red</strong>。鮮紅是 scarlet，深紅是 crimson，酒紅是 burgundy，栗色是 maroon。「有點紅、偏紅」說 reddish。", "red"),
    ("c-yellow", "黃色＝yellow", "黃色英文：yellow",
     "黃色的英文是 <strong>yellow</strong>。檸檬黃是 lemon，芥末黃是 mustard，琥珀色是 amber，金色是 gold。「偏黃」說 yellowish。", "yellow"),
    ("c-green", "綠色＝green", "綠色英文：green",
     "綠色的英文是 <strong>green</strong>。淺綠是 light green，深綠是 dark green，森林綠是 forest green；還有橄欖綠 olive、萊姆綠 lime、薄荷綠 mint、翠綠 emerald、玉綠 jade。", "green"),
    ("c-orange", "橘色＝orange", "橘色、橙色英文：orange",
     "橘色和橙色都是 <strong>orange</strong>，和柳橙是同一個字。偏淡的桃色是 peach，杏色是 apricot，偏紅的珊瑚色是 coral。", "orange"),
    ("c-white", "白色＝white", "白色英文：white",
     "白色的英文是 <strong>white</strong>。象牙白是 ivory，奶油色是 cream，米色是 beige，珍珠白是 pearl。", "white"),
    ("c-pink", "粉紅色＝pink", "粉紅色英文：pink",
     "粉紅色的英文是 <strong>pink</strong>。玫瑰色是 rose，鮭魚粉是 salmon，偏紫的亮粉紅是 magenta（洋紅色）。", "pink"),
    ("c-black", "黑色＝black", "黑色、灰色英文：black、gray",
     "黑色的英文是 <strong>black</strong>，灰色美式寫 <strong>gray</strong>、英式寫 grey，深灰的炭灰色是 charcoal。", "black"),
]

def color_chips():
    chips = "".join(f'<a href="#{a}">{lab}</a>' for a, lab, *_ in COLOR_NOTES)
    return f'<nav class="m-chips reveal" aria-label="常被查的顏色英文">{chips}</nav>'

def color_passages():
    out = []
    for a, _, h, txt, w in COLOR_NOTES:
        out.append(f'<h3 id="{a}">{h}</h3><p>{txt}<a href="/pronunciation/{w}/">{w} 怎麼唸</a></p>')
    return '<div class="prose reveal">' + "".join(out) + "</div>"

# 2026-11-12 (CTR plan batch 3): for 職業英文 the two pages above us (soeasyedu, VoiceTube) lead with
# company job titles and departments; this page had neither.
JOB_TITLES = [
    ("CEO（Chief Executive Officer）", "執行長"), ("chairman", "董事長"), ("president", "總裁"),
    ("general manager", "總經理"), ("vice president", "副總裁／副總經理"), ("director", "處長／總監"),
    ("manager", "經理"), ("assistant manager", "副理"), ("supervisor", "主管"), ("team leader", "組長"),
    ("specialist", "專員"), ("assistant", "助理"), ("secretary", "祕書"), ("intern", "實習生"),
    ("employee／staff", "員工"), ("co-worker／colleague", "同事"),
]
DEPARTMENTS = [
    ("Human Resources（HR）", "人資部"), ("Sales", "業務部"), ("Marketing", "行銷部"),
    ("Finance", "財務部"), ("Accounting", "會計部"), ("Information Technology（IT）", "資訊部"),
    ("Research and Development（R&D）", "研發部"), ("Customer Service", "客服部"),
    ("Purchasing", "採購部"), ("Legal", "法務部"), ("Administration", "行政部"),
    ("Production", "生產部"), ("Quality Assurance（QA）", "品保部"), ("Public Relations（PR）", "公關部"),
]

DAY_NOTES = [
    ("mon", "名字是「月亮日」（Moon-day）。", "I have English class on Mondays.", "我每個星期一有英文課。"),
    ("tue", "和星期四 Thursday 都是 T 開頭：<strong>Tu 是二、Th 是四</strong>。", "We have PE on Tuesday.", "我們星期二有體育課。"),
    ("wed", "唸作「wenz-day」，中間的 d 不發音，但拼字一定要寫。", "Elementary school ends at noon on Wednesday.", "國小星期三只上半天。"),
    ("thu", "th 要輕咬舌頭發音，不是 s 也不是 f。next、this、last 前面不加 on。", "The test is next Thursday.", "考試在下星期四。"),
    ("fri", "TGIF 就是 Thank God It's Friday——終於星期五了。", "Let's watch a movie on Friday night.", "星期五晚上一起看電影吧。"),
    ("sat", "名字來自土星 Saturn。", "We go to the park on Saturdays.", "我們每個星期六去公園。"),
    ("sun", "名字是「太陽日」。美式月曆一週從星期日開始。", "See you on Sunday!", "星期天見！"),
]

def day_passages():
    out = []
    for (aid, note, ex, ex_zh), (en, zh, abbr, _) in zip(DAY_NOTES, D):
        out.append(f'<h3 id="{aid}">{zh}英文：{en}（{abbr}）</h3>'
                   f'<p>{zh}的英文是 <strong>{en}</strong>，縮寫 {abbr}，第一個字母永遠大寫。{note}'
                   f'例句：<em>{ex}</em>（{ex_zh}）<a href="/pronunciation/{en.lower()}/">{en} 怎麼唸</a></p>')
    return '<div class="prose reveal">' + "".join(out) + "</div>"

PAGES = {
"english-numbers-guide": dict(
  target="英文數字", index=5.04,
  h1="英文數字 1-100 完整對照表：唸法、拼法與 13／30 的分辨方法",
  title="英文數字1-100對照表：唸法、拼法與13／30怎麼分｜埃森美語",
  desc="英文數字 0 到 100 完整對照表，每個數字附英文拼法與中文。另有 -teen 與 -ty 的重音分辨法（13 還是 30）、序數與基數的差別、連字號規則與唸電話號碼的方式——美籍持證教師整理，可點聽發音。",
  hero="英文數字看起來簡單，真正會卡住的只有三個地方：13 和 30 分不出來、超過 20 忘記加連字號、序數和基數搞混。下面先給完整的 0–100 對照表，再逐一拆這三個問題。",
  body=lambda: (
    sec("0-100 完整對照表",
      prose("每個數字都附中文與阿拉伯數字，可以直接點喇叭聽發音。20 以後的規則是固定的：<strong>幾十 + 連字號 + 個位數</strong>，例如 21 是 twenty-one、47 是 forty-seven。")
      + number_chips()
      + tbl([[r["extra"], r["en"], r["zh"]] for r in N], ["數字", "英文", "中文"]))
    + sec("常被查的數字英文：11、12、13、30 怎麼寫",
      prose("下面是最常被查的幾個數字，每個附上序數（第幾）和拼字陷阱；其他數字直接看上面的對照表。")
      + number_passages(), soft=True)
    + sec("13 還是 30？台灣學生最常聽錯的一組",
      prose("這組是聽力考試的固定考點，也是點餐、報價、聽門牌號碼時最容易出錯的地方。差別<strong>不在字母，在重音</strong>：",
        "<strong>-teen 結尾（13–19）重音在後面</strong>：thir<em>TEEN</em>、four<em>TEEN</em>、fif<em>TEEN</em>，最後一個音節唸得又長又響。<br>"
        "<strong>-ty 結尾（20–90）重音在前面</strong>：<em>THIR</em>-ty、<em>FOR</em>-ty、<em>FIF</em>-ty，尾巴輕輕帶過。",
        "還有一個輔助線索：-teen 的尾音是清楚的 /n/，-ty 的尾音在美式英語裡常被唸成輕彈音，聽起來接近 /d/——thirty 聽起來像「thir-dee」。兩個線索一起用，幾乎不會錯。"))
    + sec("拼字規則：連字號、不規則拼法與 hundred",
      prose("<strong>連字號只用在 21–99 之間的兩位數</strong>：twenty-one、fifty-six、ninety-nine。整十（twenty、thirty）和一百（one hundred）都不加。",
        "<strong>四個不規則拼法要單獨記</strong>：four 有 u，但 forty <em>沒有</em> u（不是 fourty）；five 變 fifteen 和 fifty；nine 的序數 ninth 要去掉 e（但 ninety 保留 e）；eight 加 een 變 eighteen、加 y 變 eighty。",
        "<strong>hundred 不加 s</strong>：two hundred 不是 two hundreds。只有在表示「數百個」這種模糊數量時才用複數：hundreds of people（好幾百人）。"), soft=True)
    + sec("序數：first、second、third 怎麼用",
      prose("基數（cardinal）回答「幾個」，序數（ordinal）回答「第幾」。日期、樓層、名次、生日都用序數：<strong>May 5th</strong>、the <strong>3rd</strong> floor、he came <strong>2nd</strong>。",
        "前三個不規則：one→first、two→second、three→third。之後大多加 -th：fourth、fifth（注意拼法）、sixth、seventh、eighth（只加 h）、ninth（去 e）、twelfth（ve→f）。"
        "幾十的序數把 y 換成 ie 再加 th：twenty→twentieth、forty→fortieth。完整用法整理在 <a href=\"/ordinal-numbers-english/\">英文序數</a>。"))
    + sec("數字的實際唸法：電話、年份與小數",
      prose("<strong>電話號碼</strong>一個數字一個數字唸，0 唸成 “oh” 或 “zero”；連續兩個相同數字可以用 double：0932 唸 “oh nine three two”。",
        "<strong>年份</strong>通常拆成兩半：1998 唸 nineteen ninety-eight；2026 唸 twenty twenty-six 或 two thousand twenty-six。",
        "<strong>小數</strong>的點唸 point，後面一位一位唸：3.14 是 three point one four。<strong>金額</strong>則把單位放中間：$5.50 唸 five fifty 或 five dollars and fifty cents。"), soft=True)
    + sec("英文數字常見問題", faq([
      ("13 和 30 到底怎麼分？", "聽重音。13 是 thir<em>TEEN</em>，重音在後；30 是 <em>THIR</em>-ty，重音在前。美式英語裡 thirty 的 t 還會弱化成接近 /d/ 的輕彈音，聽起來像「thir-dee」。念不確定時，可以改說 “one three” 或 “three zero” 確認。"),
      ("為什麼是 forty 不是 fourty？", "這是英文拼字史上的一個例外，沒有規則可循，只能記。four、fourteen 都有 u，唯獨 forty 沒有。同類要單獨記的還有 five→fifteen／fifty、nine→ninety。"),
      ("100 要說 one hundred 還是 a hundred？", "兩個都對。a hundred 比較口語，one hundred 比較正式、也用在需要強調數量的時候。但前面有其他數字時只能用 one：one hundred and twenty（120）。"),
      ("英文數字要加連字號嗎？", "21 到 99 之間的兩位數要：twenty-one、ninety-nine。整十和一百以上不用。寫作文時這個細節常被扣分。"),
      ("幾歲開始教英文數字比較好？", "學齡前就可以從 1–10 的口語開始，重點是聽和說，不是拼。國小低年級加到 20 並開始認字形，中年級再處理 -teen／-ty 的重音差別與序數——那時候孩子的聽辨能力才跟得上。"),
      ("零要唸 zero 還是 oh？", "報電話號碼、房號、年份時唸 “oh”；數學、運動比分、溫度唸 zero。球類比賽的 0 分在英式英語還會唸成 nil，網球則是 love。"),
    ]))
    + cta("數字是最早學、也最早忘記怎麼「用」的一課。我們的課堂用點餐、報時間、比價這些真實情境練，孩子講出來的不是背過的表，是能用的句子。")),
  faq_n=6),

"months-english": dict(
  target="英文月份", index=3.74,
  h1="1-12 月份英文對照表：縮寫、唸法與 in／on 用法一次搞懂",
  title="月份英文1-12月：縮寫、唸法、日期寫法與介系詞用法｜埃森美語",
  desc="1 到 12 月的英文與縮寫完整對照，附天數與唸法；Feb.、Apr.、May、Jun. 常見縮寫一次查清楚，並說明月份前面用 in 還是 on、美式與英式日期寫法的差別——美籍持證教師整理，可點聽發音。",
  hero="月份英文最常被問的其實不是「三月怎麼說」，而是「Jun. 是六月還是七月」「日期前面要用 in 還是 on」。下面先給完整對照表，再把這幾個實際會用到的問題講清楚。",
  body=lambda: (
    sec("1-12 月英文對照表",
      prose("縮寫規則很一致：<strong>取前三個字母加句點</strong>。唯一的例外是 May——它只有三個字母，所以不縮寫、也不加點。September 兩種縮寫都通行（Sep. 與 Sept.）。")
      + month_chips()
      + tbl([[f"{i+1} 月", m[0], m[1], m[2], m[3]] for i, m in enumerate(M)],
            ["月份", "英文", "中文", "縮寫", "天數"]))
    + sec("Jun.、Jul.、Apr.、Jan. 各是幾月？",
      prose("這四個是最常被搜尋的縮寫（Jun. 和 Jul. 尤其容易看錯）。十二個月一次列出：<br>"
        "<strong>Jan.</strong> 一月　<strong>Feb.</strong> 二月　<strong>Mar.</strong> 三月　<strong>Apr.</strong> 四月<br>"
        "<strong>May</strong> 五月（不縮寫）　<strong>Jun.</strong> 六月　<strong>Jul.</strong> 七月　<strong>Aug.</strong> 八月<br>"
        "<strong>Sep./Sept.</strong> 九月　<strong>Oct.</strong> 十月　<strong>Nov.</strong> 十一月　<strong>Dec.</strong> 十二月",
        "最容易混的是 <strong>Jun. 和 Jul.</strong>（六月與七月）、<strong>Mar. 和 May</strong>（三月與五月）。記法：六月 June 和七月 July 都是 J 開頭，<em>Jun</em>e 的 n 在前、<em>Jul</em>y 的 l 在後，照字母順序排就對了。")
      + month_passages(), soft=True)
    + sec("月份前面用 in 還是 on？",
      prose("這是月份最常錯的地方，規則其實只有一條：<strong>範圍越大用 in，越精確用 on</strong>。",
        "<strong>in + 月份</strong>（只講月，不講日）：in May、in December。<br>"
        "<strong>on + 完整日期</strong>（有日）：on May 5、on December 25th。<br>"
        "<strong>from…to…</strong> 表示期間：from March to June。",
        "同一條規則也適用年份（in 2026）、季節（in summer）與星期（on Monday）。想一次看完，可以讀 <a href=\"/days-of-week-english/\">星期英文</a>。"))
    + sec("日期寫法：美式與英式差在哪",
      prose("<strong>美式</strong>是「月-日-年」：May 5, 2026，縮寫成 5/5/2026 時月份在前。<br>"
        "<strong>英式</strong>是「日-月-年」：5 May 2026，縮寫成 5/5/2026 時日在前。",
        "所以 <strong>03/04/2026</strong> 在美國是三月四日、在英國是四月三日——完全不同的兩天。寫給國外的信件或報名表，最安全的做法是<strong>把月份拼出來</strong>：4 March 2026，這樣沒有任何誤會空間。",
        "台灣的學校與官方文件多採英式或 ISO 格式（2026-03-04）。劍橋與全民英檢的報名表通常會標明格式，填之前先看一眼。"), soft=True)
    + sec("月份的由來：為什麼九月是 September",
      prose("英文月份幾乎都來自拉丁文與羅馬神話，知道由來會好記很多：<strong>January</strong> 來自雙面神 Janus（門與開始）、<strong>March</strong> 來自戰神 Mars、<strong>July</strong> 紀念凱撒 Julius Caesar、<strong>August</strong> 紀念奧古斯都 Augustus。",
        "最有趣的是 9 到 12 月：<strong>Sept-</strong>（七）、<strong>Oct-</strong>（八）、<strong>Nov-</strong>（九）、<strong>Dec-</strong>（十）。這些字根和月份數字差了兩位，因為古羅馬曆一年只有十個月、從三月開始算。"
        "同樣的字根今天還在用：octopus（八爪章魚）、decade（十年），記住字根就同時記住兩組字。"))
    + sec("每個月的星座英文",
      prose("星座是孩子最愛問、也最容易把月份記住的一條線——自己的星座跨哪兩個月，講一次就記得。英文星座名幾乎都來自拉丁文；起訖日期依年份可能差一天，以當年星曆為準。")
      + tbl([["摩羯座", "Capricorn", "12/22–1/19"], ["水瓶座", "Aquarius", "1/20–2/18"], ["雙魚座", "Pisces", "2/19–3/20"],
             ["牡羊座", "Aries", "3/21–4/19"], ["金牛座", "Taurus", "4/20–5/20"], ["雙子座", "Gemini", "5/21–6/20"],
             ["巨蟹座", "Cancer", "6/21–7/22"], ["獅子座", "Leo", "7/23–8/22"], ["處女座", "Virgo", "8/23–9/22"],
             ["天秤座", "Libra", "9/23–10/22"], ["天蠍座", "Scorpio", "10/23–11/21"], ["射手座", "Sagittarius", "11/22–12/21"]],
            ["星座", "英文", "日期"]))
    + sec("每個月有哪些節日：英文怎麼說",
      prose("節日是月份最自然的用法：I was born in <em>December</em>, so my birthday is near <em>Christmas</em>. 農曆節日每年落在不同月份，表裡標的是最常見的那一個。")
      + tbl([["1 月", "New Year's Day", "元旦（1/1）"], ["1–2 月", "Lunar New Year / Chinese New Year", "農曆新年（依農曆）"],
             ["2 月", "Valentine's Day", "情人節（2/14）"], ["2 月", "Peace Memorial Day", "和平紀念日（2/28）"],
             ["4 月", "Children's Day", "兒童節（4/4）"], ["4 月", "Tomb Sweeping Day", "清明節（4/4 或 4/5）"],
             ["5 月", "Labor Day", "勞動節（5/1）"], ["5 月", "Mother's Day", "母親節（五月第二個星期日）"],
             ["5–6 月", "Dragon Boat Festival", "端午節（依農曆）"], ["7–8 月", "summer vacation", "暑假"],
             ["8 月", "Father's Day", "父親節（台灣 8/8）"], ["9 月", "Teachers' Day", "教師節（9/28）"],
             ["9–10 月", "Mid-Autumn Festival / Moon Festival", "中秋節（依農曆）"], ["10 月", "Double Tenth Day", "國慶日（10/10）"],
             ["10 月", "Halloween", "萬聖節（10/31）"], ["11 月", "Thanksgiving", "感恩節（美國，十一月第四個星期四）"],
             ["12 月", "Christmas", "聖誕節（12/25）"], ["12 月", "New Year's Eve", "跨年夜（12/31）"]],
            ["月份", "英文", "節日"]))
    + sec("季節與學期：各是哪幾個月",
      prose("季節前面用 <strong>in</strong>（in summer），而且<strong>不大寫</strong>——這是和月份最容易搞混的一點。autumn 是英式、fall 是美式，兩個都對。")
      + tbl([["spring 春天", "3–5 月", "in spring"], ["summer 夏天", "6–8 月", "in summer"], ["autumn / fall 秋天", "9–11 月", "in autumn（英）／in fall（美）"], ["winter 冬天", "12–2 月", "in winter"],
             ["first semester 上學期", "9 月–1 月", "in the first semester"], ["winter vacation 寒假", "1–2 月", "during winter vacation"],
             ["second semester 下學期", "2 月–6 月", "in the second semester"], ["summer vacation 暑假", "7–8 月", "during summer vacation"]],
            ["季節／學期", "月份", "怎麼說"]), soft=True)
    + sec("月份英文常見問題", faq([
      ("月份的英文開頭要大寫嗎？", "要。英文的月份和星期都是專有名詞，句中也一定大寫：I was born in <em>May</em>。這是作文最常被扣分的小細節之一，季節（spring、summer）則<strong>不</strong>大寫。"),
      ("May 為什麼沒有縮寫？", "因為它本身只有三個字母，縮寫不會比較短。同樣道理，短的月份不縮寫；縮寫要加句點，代表後面還有字母被省略——May 沒有省略任何字母，所以也不加點。"),
      ("Sep. 和 Sept. 哪一個對？", "兩個都對。Sept. 是傳統寫法，美國新聞寫作也用 Sept.；Sep. 和其他月份一樣是三個字母，月曆、表單和電腦系統多半用它。同一份文件裡選一種用到底就好。"),
      ("in May 還是 on May？", "只講月份用 in（in May）；有指定到哪一天才用 on（on May 5）。判斷方式很簡單：句子裡有沒有日期數字。"),
      ("月份要怎麼幫孩子記？", "不要一次背十二個。先記和孩子有關的三個——生日的月份、開學的九月、過年的一二月——有情境就記得住。接著用字根補上 9 到 12 月，最後再處理縮寫。"),
      ("Jun 是幾月？", "Jun. 是 June 的縮寫，<strong>六月</strong>，30 天。最容易和 Jul.（July，七月）看錯：n 是六月、l 是七月。"),
      ("Jul 是幾月？", "Jul. 是 July 的縮寫，<strong>七月</strong>，31 天。台灣的暑假就從七月開始：Summer vacation starts in July."),
      ("寫日期時 5 要寫成 5th 嗎？", "口說一定唸序數（May fifth），書寫則兩種都可以：May 5 和 May 5th 都正確，美式正式文件偏好不加 th。重點是同一份文件保持一致。"),
    ]), soft=True)
    + cta("月份、日期、時間這種「每天都會用到」的英文，最怕只認得字、講不出口。我們的小班課每堂都有真實情境的口說練習，講錯當場就被美籍老師接住。")),
  faq_n=6),

"days-of-week-english": dict(
  target="星期英文", index=1.21,
  h1="星期英文對照表：七天的唸法、縮寫與 on Monday 的用法",
  title="星期英文：一到日對照表、縮寫、唸法與介系詞用法｜埃森美語",
  desc="星期一到星期日的英文、縮寫與中文完整對照；說明為什麼星期要大寫、on Monday 與 on Mondays 的差別、weekday 與 weekend 怎麼用，以及七天名稱的北歐神話由來——美籍持證教師整理，可點聽發音。",
  hero="星期只有七個字，卻是國小英文最早考、也最常拼錯的一組。難點不在背，在三件事：大寫、縮寫，以及「星期一」和「每個星期一」在英文裡是兩個不同的說法。",
  body=lambda: (
    sec("星期英文完整對照表",
      prose("縮寫一樣是取前三個字母加句點。Tuesday 和 Thursday 因為都是 T 開頭，常見四個字母的縮寫（Tues.、Thurs.）以免混淆。")
      + tbl([[d[0], d[1], d[2], d[3]] for d in D], ["英文", "中文", "縮寫", "口語"])
      + day_passages())
    + sec("星期一定要大寫",
      prose("英文的星期是<strong>專有名詞</strong>，不管出現在句子哪個位置都要大寫：See you on <em>Friday</em>。這一條和月份相同，也是台灣學生作文最常見的扣分點。",
        "對照組：季節（spring、summer、autumn、winter）和一天的時段（morning、afternoon、evening）都是普通名詞，<strong>不</strong>大寫。"), soft=True)
    + sec("on Monday 和 on Mondays 差在哪",
      prose("差一個 s，意思完全不同：",
        "<strong>on Monday</strong> = 這個星期一（特定的某一天）。<em>I have a test on Monday.</em><br>"
        "<strong>on Mondays</strong> = 每個星期一（習慣、規律）。<em>I have English class on Mondays.</em><br>"
        "也可以寫成 <strong>every Monday</strong>，意思一樣但更強調。",
        "另外三個常用說法：<strong>this Monday</strong>（本週一）、<strong>next Monday</strong>（下週一）、<strong>last Monday</strong>（上週一）——這三個前面<strong>不加</strong> on。月份的 in／on 規則整理在 <a href=\"/months-english/\">月份英文</a>。"))
    + sec("weekday、weekend 與一週從哪天開始",
      prose("<strong>weekday</strong> 指週一到週五的上班上課日；<strong>weekend</strong> 指週六與週日。注意介系詞：美式用 <em>on the weekend</em>，英式用 <em>at the weekend</em>，兩個都對。",
        "一週從哪天開始其實沒有標準答案：美國、加拿大、日本的月曆多從<strong>星期日</strong>開始；歐洲與 ISO 國際標準從<strong>星期一</strong>開始。台灣的月曆兩種都看得到。填國外表格遇到 “first day of week” 時，看它自己的月曆怎麼排最準。"), soft=True)
    + sec("七天的名字從哪來",
      prose("英文的星期名稱一半來自北歐神話、一半來自天體，記住由來就不容易拼錯：",
        "<strong>Sunday</strong> 太陽日、<strong>Monday</strong> 月亮日（Moon-day）、<strong>Tuesday</strong> 戰神 Tyr、"
        "<strong>Wednesday</strong> 主神 Odin（Woden's day，所以中間那個不發音的 d 一定要寫）、"
        "<strong>Thursday</strong> 雷神 Thor、<strong>Friday</strong> 愛神 Frigg、<strong>Saturday</strong> 土星 Saturn。",
        "Wednesday 是全班拼字考的頭號殺手。教孩子拆成 <strong>Wed-nes-day</strong> 三段唸出來（明明唸 /ˈwɛnzdeɪ/，但拼的時候刻意唸出中間的 d），一次就記住。"))
    + sec("七天名稱的由來對照表",
      prose("上一段的整理版。拼字卡住時想一下那個字的來源，特別是 Wednesday 中間的 d 和 Thursday 的 h。")
      + tbl([["Sunday", "Sun 太陽", "太陽日"], ["Monday", "Moon 月亮", "月亮日"], ["Tuesday", "Tiw／Tyr 戰神", "提爾之日"],
             ["Wednesday", "Woden／Odin 主神", "奧丁之日（中間的 d 不發音）"], ["Thursday", "Thor 雷神", "索爾之日"],
             ["Friday", "Frigg 愛與婚姻女神", "芙麗格之日"], ["Saturday", "Saturn 土星／農神", "薩圖恩之日"]],
            ["英文", "來源", "意思"]))
    + sec("星期的常用片語：什麼時候加 on",
      prose("規則只有一條：<strong>單獨一個星期名詞前面加 on</strong>；前面已經有 this／next／last／every 時<strong>不加</strong>。下面十二個片語涵蓋日常九成的用法。")
      + tbl([["on Monday", "（這個）星期一", "I have a test on Monday."], ["on Mondays", "每個星期一", "We have PE on Mondays."],
             ["every Monday", "每個星期一（強調）", "She calls every Monday."], ["this Monday", "本週一", "See you this Monday."],
             ["next Monday", "下週一", "The exam is next Monday."], ["last Monday", "上週一", "It rained last Monday."],
             ["Monday morning", "星期一早上", "I'm busy Monday morning."], ["by Monday", "星期一之前（截止）", "Hand it in by Monday."],
             ["until Monday", "到星期一為止", "The shop is closed until Monday."], ["from Monday to Friday", "週一到週五", "We work from Monday to Friday."],
             ["a week from Monday", "下下週一", "Let's meet a week from Monday."], ["Monday through Friday", "週一至週五（美式）", "Open Monday through Friday."]],
            ["片語", "中文", "例句"]))
    + sec("平日、週末、連假：相關單字",
      prose("這一組字在課表、行事曆和請假單裡天天出現，和七天一起記最省力。")
      + tbl([["weekday", "平日（週一到週五）"], ["weekend", "週末"], ["long weekend", "連假"], ["public holiday", "國定假日"],
             ["day off", "休假日"], ["workday / school day", "上班日／上課日"], ["midweek", "週中（週三前後）"],
             ["weekly", "每週的"], ["fortnight", "兩週（英式）"], ["TGIF", "Thank God It's Friday，終於星期五了"]],
            ["英文", "中文"]), soft=True)
    + sec("星期英文常見問題", faq([
      ("星期的英文需要大寫嗎？", "需要，任何位置都要。星期和月份都是專有名詞。季節和早中晚則不用大寫，這組對比常出現在考題裡。"),
      ("Wednesday 為什麼有不發音的 d？", "它來自北歐主神 Odin 的古英文名 Woden——Woden's day。發音隨著時間簡化成 /ˈwɛnzdeɪ/，拼字卻保留了原本的 d。拼的時候刻意唸成「Wed-nes-day」就不會漏。"),
      ("on Monday 和 on Mondays 有什麼不同？", "on Monday 指特定的這個星期一；on Mondays（或 every Monday）指每週固定的星期一。講課表、社團、固定行程用複數。"),
      ("this Monday 前面要加 on 嗎？", "不用。this／next／last 開頭的時間片語本身就當副詞用：See you next Monday，不是 on next Monday。"),
      ("一週的第一天是星期日還是星期一？", "看標準。美式月曆和日本多從星期日起算，歐洲與 ISO 8601 國際標準從星期一起算。台灣兩種都有，填表時以該表自己的月曆為準。"),
      ("Wed 是星期幾？", "Wed. 是 Wednesday 的縮寫，<strong>星期三</strong>。T 開頭的兩天最容易看錯：Tue.／Tues. 是星期二，Thu.／Thurs. 是星期四。"),
      ("孩子怎麼記七天最快？", "配課表記，不要照順序背。把孩子每天實際在做的事接上去——Monday 有英文課、Wednesday 要游泳——七天兩三天就記熟，而且是能用的。"),
    ]), soft=True)
    + cta("星期、月份、時間這些字，真正的驗收是「聽到就反應得過來」。我們的課堂每天用英文問行程，孩子想的時間會越來越短。")),
  faq_n=6),
}

PAGES.update({
"colors-english-vocabulary": dict(
  target="顏色英文", index=1.28,
  h1="顏色英文對照表：62 個常用顏色、深淺說法與 color／colour 的差別",
  title="顏色英文62個對照表：深淺說法、拼法差異與形容詞順序｜埃森美語",
  desc="顏色英文完整對照表，收錄 62 個常用顏色與中文對照，分基本色、深淺、紅粉紫、黃橙棕與藍綠五組；並說明 color 與 colour 的拼法差別、light／dark 的用法，以及顏色在形容詞裡的正確位置。",
  hero="顏色是孩子最早學會的一批英文單字，但大多數人停在十個基本色就沒再往下走。下面這份表收了 62 個，分成五組——先給表，再講三個真正會用到的規則。",
  body=lambda: (
    sec("顏色英文對照表（62 個）",
      prose("按色系分組，找起來比按字母快，每個顏色旁邊附色塊。深淺的說法在第二組，實際寫作最常用到。")
      + color_chips()
      + color_grouped())
    + sec("常被查的顏色英文：藍色、咖啡色、紫色怎麼說",
      prose("下面是最常被查的十組顏色，每組附上深淺與相近色的說法；點「怎麼唸」可以聽發音。")
      + color_passages(), soft=True)
    + sec("color 還是 colour？",
      prose("<strong>color 是美式，colour 是英式</strong>，兩個都正確。同一組差異還有 gray（美）／grey（英）。",
        "台灣的審定教科書（康軒、翰林、南一）採<strong>美式</strong>拼法，多益也是美式；劍橋與全民英檢兩種都接受。"
        "我們教的是美式英語，所以本頁一律以美式拼法為主。考試不會因為你用另一套而扣分，但<strong>同一篇文章裡必須一致</strong>——這才是真正會被扣分的地方。"), soft=True)
    + sec("深淺怎麼說：light、dark 與 -ish",
      prose("<strong>light + 顏色</strong> = 淺（light blue 淺藍）；<strong>dark + 顏色</strong> = 深（dark green 深綠）。",
        "<strong>pale</strong> 比 light 更淡、偏無血色；<strong>bright</strong> 是鮮豔；<strong>deep</strong> 比 dark 更濃郁。",
        "口語裡還有一個好用的字尾 <strong>-ish</strong>，表示「有點…色的」：reddish（偏紅）、greenish（帶點綠）。不確定是什麼顏色時特別好用。"))
    + sec("顏色放在形容詞的哪個位置",
      prose("英文形容詞有固定順序，顏色排在<strong>倒數第三</strong>：<em>數量 → 評價 → 大小 → 形狀 → 年齡 → 顏色 → 來源 → 材質 → 用途 → 名詞</em>。",
        "所以是 <strong>a big old red wooden box</strong>，不是 a red old big wooden box。母語者不會背這個順序，但講錯會立刻聽出來。",
        "實務上很少同時用到五個形容詞，記住「<strong>顏色永遠緊貼在材質前面</strong>」就夠應付大部分句子。"), soft=True)
    + sec("顏色英文常見問題", faq([
      ("color 和 colour 哪個對？", "都對。color 是美式、colour 是英式，gray／grey 同理。台灣審定教科書與多益用美式，劍橋和全民英檢兩種都收。我們教美式，重點是同一篇文章從頭到尾一致。"),
      ("淺藍色的英文是什麼？", "light blue。更淡可以說 pale blue，天空那種藍是 sky blue，很淺的嬰兒藍是 baby blue。深藍則是 dark blue 或 navy。"),
      ("顏色可以當名詞用嗎？", "可以。Red is my favorite color（紅色是我最喜歡的顏色）裡 red 就是名詞。當形容詞時放在名詞前：a red car。"),
      ("金色銀色算顏色嗎？", "算，gold 和 silver 既是金屬也是顏色。它們同時可以當名詞和形容詞：a gold medal、painted silver。"),
      ("孩子幾歲學顏色最好？", "學齡前就可以，顏色是最容易「指著實物說」的一類字。建議直接在生活裡教——穿衣服、吃水果、玩積木時順口問一句，比看字卡有效得多。"),
      ("為什麼有些顏色要加 -ish？", "-ish 表示「大約、有點」，用在不確定或介於兩色之間時：reddish 偏紅、yellowish 偏黃。這個字尾也能用在其他形容詞上，像 tallish（有點高）。"),
    ]), soft=True)
    + cta("顏色、水果、動物這些字，孩子背得起來卻用不出來，原因通常是從沒在句子裡講過。我們的課堂用實物和遊戲練，說出口的頻率比看字卡高得多。")),
  faq_n=6),

"fruits-english-vocabulary": dict(
  target="水果英文", index=1.19,
  h1="水果英文對照表：101 種水果，含芭樂、蓮霧、釋迦等台灣水果說法",
  title="水果英文101種對照表：台灣水果的英文怎麼說｜埃森美語",
  desc="水果英文完整對照表，收錄 101 種水果與中文對照，特別整理芭樂、蓮霧、釋迦、龍眼、楊桃等台灣常見水果的正確英文說法；並說明水果的可數與不可數、a 與 an 的選擇——美籍持證教師整理。",
  hero="市面上的水果英文表幾乎都是從國外教材直接翻過來的，所以查得到 apple、blueberry，卻查不到芭樂和蓮霧——偏偏那才是台灣孩子天天吃、最想講的。這份表把台灣水果放在第一組。",
  body=lambda: (
    sec("水果英文對照表（101 種）",
      prose("第一組是台灣市場買得到、國外教材通常沒有的水果。這些名稱在英語系國家也通用，點餐或跟外師介紹時直接說就懂。")
      + grouped([(g[0], [[w, z] for w, z in g[1]]) for g in DATA["fruits"]], ["英文", "中文"]))
    + sec("台灣水果的英文，為什麼常常查不到",
      prose("因為很多熱帶水果在英語系國家不常見，名稱沒有完全統一。幾個實用提醒：",
        "<strong>蓮霧</strong>最通行的說法是 wax apple，也有人說 rose apple 或 java apple。<br>"
        "<strong>釋迦</strong>是 sugar apple 或 custard apple（嚴格說是不同品種，但日常混用）。<br>"
        "<strong>芭樂</strong>是 guava，重音在第一音節：<em>GUA</em>-va。<br>"
        "<strong>楊桃</strong>是 star fruit，因為橫切面是星形——這個字孩子一聽就記住。",
        "遇到真的沒有對應字的水果，母語者的做法是<strong>描述它</strong>：It's a bit like a pear, but crunchier. 這比硬記一個沒人用的譯名實用得多。"), soft=True)
    + sec("水果是可數還是不可數",
      prose("<strong>一顆一顆算的水果是可數的</strong>：an apple、two bananas、three oranges。",
        "<strong>切開或當成食材時變不可數</strong>：Would you like some watermelon?（來點西瓜嗎）——這裡不會說 a watermelon，因為指的是切好的果肉。",
        "<strong>a 還是 an 看發音，不是看字母</strong>：an apple、an orange（母音開頭）；a banana、a pear（子音開頭）。注意 <strong>a</strong>n <strong>a</strong>vocado 是 an，但 <strong>a</strong> uniform 卻是 a——因為 uniform 的開頭唸 /j/，是子音。"))
    + sec("水果英文常見問題", faq([
      ("芭樂的英文怎麼說？", "guava，重音在第一音節。這個字在英語系國家通用，果汁和果醬上都看得到，直接說就懂。"),
      ("蓮霧的英文是什麼？", "最通行的是 wax apple（字面「蠟蘋果」，因為表皮光亮）。也有人說 rose apple 或 java apple，三種在英語系國家都有人用。"),
      ("釋迦的英文怎麼說？", "sugar apple 或 custard apple。嚴格說兩者是不同品種，但日常對話裡混用不會造成誤解。台東鳳梨釋迦則常譯為 atemoya。"),
      ("水果前面要加 a 還是 an？", "看開頭的發音：母音開頭用 an（an apple、an orange、an avocado），子音開頭用 a（a banana、a guava）。判斷依據是聲音不是字母。"),
      ("一串香蕉的英文怎麼說？", "a bunch of bananas。其他常用單位：a bunch of grapes（一串葡萄）、a slice of watermelon（一片西瓜）、a basket of strawberries（一籃草莓）。"),
      ("怎麼讓孩子記住水果英文？", "去一趟市場或超市，邊走邊說。水果是最適合實物教學的一類字——看得到、摸得到、吃得到，記憶點比字卡強太多。回家再用那幾個字造一句就夠了。"),
    ]), soft=True)
    + cta("水果、顏色、動物這些生活單字，最好的練法是真的拿來用。我們的小班課用實物和情境對話練，孩子講的是自己的生活，不是課本例句。")),
  faq_n=6),

"body-parts-english": dict(
  target="身體部位英文", index=0.49,
  h1="身體英文對照表：43 個身體部位，含 tooth／teeth 等不規則複數",
  title="身體英文對照表：43 個身體部位、不規則複數與看醫生用語｜埃森美語",
  desc="身體部位英文完整對照表，收錄 43 個部位分頭臉、上半身、下半身與體內四組；說明 tooth／teeth、foot／feet 等不規則複數，以及身體部位前面用 my 還是 the——美籍持證教師整理，可點聽發音。",
  hero="身體部位是國小英文的必考單元，也是少數「背了馬上用得到」的字——孩子不舒服、受傷、看醫生時都要講。難點只有兩個：不規則複數，和前面該放 my 還是 the。",
  body=lambda: (
    sec("身體部位英文對照表（43 個）",
      prose("依位置分四組，從頭到腳。體內器官那一組雖然低年級用不到，但健康教育和自然課會出現。")
      + grouped([(g[0], [[w, z] for w, z in g[1]]) for g in DATA["body"]], ["英文", "中文"]))
    + sec("不規則複數：teeth、feet 不加 s",
      prose("身體部位集中了英文最常見的幾個不規則複數，因為它們都是最古老的字：",
        "<strong>tooth → teeth</strong>（牙齒）、<strong>foot → feet</strong>（腳）。這兩個是母音變化，不加 s。",
        "成對的部位平常用複數：my <strong>eyes</strong>、my <strong>hands</strong>、my <strong>feet</strong>。只講其中一邊才用單數，而且通常會指明哪一邊：my <strong>left</strong> hand。",
        "還有一個容易錯的：<strong>hair</strong> 當「頭髮整體」時是不可數，沒有 s——My hair is long，不是 My hairs are long。加了 s 會變成「好幾根分開的毛髮」。"), soft=True)
    + sec("my 還是 the？",
      prose("這是台灣學生最常被糾正的一點。<strong>英文講身體部位時，前面幾乎一定要有所有格</strong>：",
        "<em>I washed <strong>my</strong> hands.</em>（不是 I washed hands）<br>"
        "<em>He broke <strong>his</strong> arm.</em>（不是 He broke arm）",
        "例外是在 <strong>介系詞片語</strong>裡，描述「打到／碰到某人的某部位」時用 the：<em>She hit me on <strong>the</strong> head.</em>、<em>He patted me on <strong>the</strong> back.</em> 這個結構固定，直接當片語記就好。"))
    + sec("身體不舒服怎麼說",
      prose("三個最常用的句型，看醫生和跟外師請假都用得上：",
        "<strong>My + 部位 + hurts.</strong> — My stomach hurts.（我肚子痛）<br>"
        "<strong>I have a + 部位 + ache.</strong> — I have a headache／toothache／stomachache.（注意這幾個是連寫）<br>"
        "<strong>I have a sore + 部位.</strong> — I have a sore throat.（喉嚨痛）",
        "痛的程度：<em>a little</em>（有點）→ <em>quite</em>（蠻）→ <em>really／very</em>（很）。孩子會講這三個級距，表達就夠用了。"), soft=True)
    + sec("身體部位英文常見問題", faq([
      ("牙齒的複數為什麼是 teeth？", "tooth／teeth 和 foot／feet 一樣，是古英文留下來的母音變化複數，不加 s。同類的還有 man／men、woman／women、child／children——都是最常用的老字。"),
      ("頭髮是 hair 還是 hairs？", "講整頭頭髮時不可數，用 hair：My hair is long。加 s 變成「好幾根分開的毛髮」，通常出現在「湯裡有根頭髮」這種語境。"),
      ("為什麼是 wash my hands 不是 wash hands？", "英文提到身體部位時前面要有所有格，說明是誰的。中文可以省略，英文不行——這是中文母語者最常見的漏字之一。"),
      ("hurt、ache、sore 有什麼不同？", "hurt 是動詞（My leg hurts）；ache 多半接在部位後面組成名詞（headache、toothache）；sore 是形容詞，指發炎紅腫的痛（a sore throat）。三個用法不同，但都表示痛。"),
      ("成對的部位要用複數嗎？", "平常講兩隻都算時用複數：my eyes、my feet。只講一邊時用單數並指明左右：my left foot。這一點和中文習慣不同，容易漏。"),
      ("孩子怎麼記身體部位最快？", "用動作記，不要用字卡。Simon Says 這類遊戲讓孩子聽到 touch your nose 就要做出動作——把字和動作綁在一起，比默背快得多，也更接近真實的使用情境。"),
    ]), soft=True)
    + cta("身體部位是孩子真的會用到的字——不舒服、受傷、上體育課都要講。我們的課堂用遊戲和情境練，讓孩子在需要的時候講得出來。")),
  faq_n=6),
})

PAGES.update({
"countries-english": dict(
  target="國家英文", index=3.21,
  h1="國家英文對照表：80 國名稱、國籍形容詞與 the 什麼時候要加",
  title="國家英文對照表：80國名稱、國籍說法與the的用法｜埃森美語",
  desc="國家英文完整對照表，收錄 80 個國家的英文名稱、中文與國籍形容詞，依亞洲、歐洲、美洲、非洲中東與大洋洲分組；並說明哪些國名前面要加 the、國家與國籍與語言的差別——美籍持證教師整理。",
  hero="國家英文最常錯的不是國名本身，是後面那一串：台灣是 Taiwan，台灣人卻不是 Taiwan people；英國前面要加 the，日本卻不用。下面先給對照表，再把這兩件事講清楚。",
  body=lambda: (
    sec("國家與國籍對照表（80 國）",
      prose("每一列都有三欄：<strong>國家</strong>、中文、以及<strong>國籍形容詞</strong>——後者同時用來說「哪裡人」和「哪一國的」。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA["countries"]],
                ["國家 Country", "中文", "國籍 Nationality"]))
    + sec("哪些國名前面要加 the",
      prose("規則其實很乾淨，只有三類國名要加 <strong>the</strong>：",
        "<strong>一、國名是複數</strong>：<em>the</em> Philippines、<em>the</em> Netherlands、<em>the</em> Marshall Islands。<br>"
        "<strong>二、國名裡有 States／Kingdom／Republic／Emirates 這類普通名詞</strong>："
        "<em>the</em> United States、<em>the</em> United Kingdom、<em>the</em> United Arab Emirates。<br>"
        "<strong>三、少數習慣用法</strong>：the Gambia、the Bahamas。",
        "其他單一名稱的國家一律<strong>不加</strong>：Japan、France、Taiwan、Brazil。"
        "一個好記的檢查法：如果國名可以拆成「形容詞＋普通名詞」（united + states），就要 the。"), soft=True)
    + sec("國家、國籍、語言：三個不一樣的字",
      prose("中文說「他是日本人、他說日文」都用同一個「日」字，英文卻可能是三個形態：",
        "<strong>Japan</strong>（國家）→ <strong>Japanese</strong>（日本人／日本的）→ <strong>Japanese</strong>（日文）——這組剛好相同。<br>"
        "<strong>Spain</strong>（國家）→ <strong>Spanish</strong>（西班牙人／的）→ <strong>Spanish</strong>（西班牙文）。<br>"
        "但 <strong>the Netherlands</strong>（國家）→ <strong>Dutch</strong>（荷蘭人／的）→ <strong>Dutch</strong>（荷蘭文）——國名和形容詞完全不同字，這類要單獨記。",
        "還有一個常錯：<strong>國籍形容詞開頭一定大寫</strong>，因為它是專有形容詞——I'm <em>Taiwanese</em>，不是 taiwanese。"))
    + sec("國籍形容詞的字尾規律",
      prose("大部分國籍形容詞照四種字尾走，記住規律比一個一個背快：",
        "<strong>-an／-ian</strong>（最多）：American、Italian、Korean、Canadian、Brazilian、Russian。<br>"
        "<strong>-ese</strong>（多為亞洲與葡語系）：Taiwanese、Japanese、Chinese、Vietnamese、Portuguese。<br>"
        "<strong>-ish</strong>（多為歐洲）：British、Spanish、Polish、Turkish、Danish、Swedish。<br>"
        "<strong>-i</strong>（多為中東）：Israeli、Iraqi、Pakistani、Saudi、Emirati。",
        "少數完全不規則：France→<strong>French</strong>、the Netherlands→<strong>Dutch</strong>、"
        "Greece→<strong>Greek</strong>、Switzerland→<strong>Swiss</strong>、Thailand→<strong>Thai</strong>。"), soft=True)
    + sec("國家英文常見問題", faq([
      ("台灣人的英文怎麼說？", "Taiwanese。可以當形容詞（Taiwanese food）也可以當名詞（I'm Taiwanese／She is a Taiwanese）。注意不說 Taiwan people——國名不能直接當形容詞用。"),
      ("英國為什麼是 the United Kingdom？", "因為 Kingdom 是普通名詞，前面要有 the。同理 the United States、the Philippines。單一專有名稱的國家（Japan、France）則不加。"),
      ("England、Britain、the UK 差在哪？", "England 只是英格蘭一地；Great Britain 包含英格蘭、蘇格蘭、威爾斯；the United Kingdom 再加上北愛爾蘭，是正式國名。填表格時通常要填 the United Kingdom。"),
      ("國籍的英文要大寫嗎？", "要。國名、國籍形容詞和語言名稱都是專有名詞，句中也大寫：I speak Chinese and English。這和月份、星期的規則一樣。"),
      ("America 和 the United States 一樣嗎？", "口語裡常常互換，但嚴格說 America 指整個美洲大陸。正式文件用 the United States 或 the USA 比較精確。"),
      ("要怎麼幫孩子記國家英文？", "從孩子有連結的國家開始——去過的、喜歡的球隊或卡通來自哪裡。接著用字尾規律（-ese、-ish、-an）成組記，而不是照字母硬背。"),
    ]), soft=True)
    + cta("國家、國籍這些字，真正用到的場合是自我介紹和聊天。我們的課堂每週都有跟美籍老師的真實對話練習，孩子講的是自己的事。")),
  faq_n=6),

"jobs-english": dict(
  target="職業英文", index=1.23,
  h1="職業英文對照表：108 種工作的英文說法與 a／an 的選擇",
  title="職業英文108種對照表：工作英文怎麼說、a與an怎麼選｜埃森美語",
  desc="職業英文完整對照表，收錄 108 種常見工作的英文與中文，依學校醫療、公共服務、商業辦公、科技工程、餐飲服務、運輸農漁、藝術媒體、服務業與上班族新興工作九組分類；並說明職業前面 a／an 的選擇與問職業的三種問法。",
  hero="「你爸爸做什麼工作？」是國小英文最早出現的對話之一，也是每年都會考的題型。難的不是單字，是三件事：職業前面要不要加 a、怎麼問、以及有些字已經不分男女了。",
  body=lambda: (
    sec("職業英文對照表（108 種）",
      prose("依領域分九組。找不到完全對應的工作時，母語者的做法是說 <em>I work in…</em> 加上行業，例如 I work in finance。")
      + grouped([(g[0], [[w, z] for w, z in g[1]]) for g in DATA["jobs"]], ["英文", "中文"]))
    + sec("公司職稱與部門英文：經理、主管、人資部怎麼說",
      prose("上面是「做什麼工作」；進了公司，名片上寫的是<strong>職稱</strong>（job title），還有你在哪個<strong>部門</strong>（department）。下面是台灣公司最常見的說法；各公司的英文職稱不完全相同，以公司自己的名片為準。",
        "說自己在哪個部門：<em>I work in the marketing department.</em>（我在行銷部工作。）口語也常直接說 <em>I'm in sales.</em>（我做業務。）")
      + grouped([("常見職稱 Job titles", JOB_TITLES), ("公司部門 Departments", DEPARTMENTS)], ["英文", "中文"]), soft=True)
    + sec("職業前面一定要加 a 或 an",
      prose("這是中文母語者最常漏的一個字。中文說「我是老師」，英文<strong>必須</strong>說 I'm <em>a</em> teacher。",
        "<strong>a 或 an 看發音</strong>：a teacher、a doctor（子音開頭）；<em>an</em> engineer、<em>an</em> artist、<em>an</em> actor（母音開頭）。"
        "注意 <strong>an hour</strong> 的 h 不發音所以用 an，但 <strong>a university</strong> 開頭唸 /j/ 是子音，所以用 a。",
        "只有在講<strong>複數</strong>或<strong>職位唯一</strong>時不加：They are teachers（複數）／She was elected president（唯一職位）。"), soft=True)
    + sec("問職業的三種說法",
      prose("<strong>What do you do?</strong> — 最自然、最常用的問法。字面是「你做什麼」，實際就是問職業。<br>"
        "<strong>What do you do for a living?</strong> — 同義但更明確，適合正式場合。<br>"
        "<strong>What's your job?</strong> — 文法沒錯，但聽起來偏生硬，母語者較少用。",
        "回答時不必只講單字，加一句情境會自然得多：<em>I'm a teacher. I teach English at an elementary school.</em>",
        "問孩子的父母時用 <strong>What does your father do?</strong>——注意這裡是 does，考卷上常在這裡設陷阱。"))
    + sec("不再分男女的職業說法",
      prose("英文近二十年有個明顯轉變：<strong>帶性別的職稱正在被中性說法取代</strong>。考試和正式寫作建議用中性的：",
        "<strong>policeman → police officer</strong>、<strong>fireman → firefighter</strong>、"
        "<strong>stewardess → flight attendant</strong>、<strong>chairman → chairperson／chair</strong>、"
        "<strong>businessman → businessperson</strong>、<strong>mailman → mail carrier</strong>。",
        "少數仍常見成對使用：actor／actress、waiter／waitress——但現在也有越來越多人一律用 actor 和 server。"
        "教孩子時直接教中性版本，不會錯也不會過時。"), soft=True)
    + sec("職業英文常見問題", faq([
      ("「我是老師」英文怎麼說？", "I'm a teacher。a 不能省略——中文可以說「我是老師」，英文的單數可數名詞前面一定要有冠詞。這是最常見的漏字之一。"),
      ("a 還是 an 怎麼決定？", "看後面那個字的開頭發音，不是字母。母音音開頭用 an：an engineer、an artist、an hour（h 不發音）。子音音開頭用 a：a teacher、a university（唸 /j/）。"),
      ("What do you do 是什麼意思？", "就是問「你做什麼工作」，不是問「你在做什麼」。問當下在做什麼要用 What are you doing?——差在時態，考試常考這組對比。"),
      ("policeman 還可以用嗎？", "還看得懂，但正式寫作和考試建議用 police officer。英文近年普遍改用中性職稱：firefighter、flight attendant、chairperson 都是同樣的轉變。"),
      ("老闆和經理的英文怎麼分？", "boss 是口語的「上司」，指直屬管你的人；manager 是正式職稱，指管理某個部門或團隊。履歷和正式場合用 manager。"),
      ("公司部門的英文怎麼說？", "部門是 department。最常見的幾個：人資部 Human Resources（HR）、業務部 Sales、行銷部 Marketing、財務部 Finance、會計部 Accounting、資訊部 IT、研發部 R&amp;D、客服部 Customer Service。說自己在哪個部門：I work in the marketing department，口語也可以說 I'm in sales。"),
      ("孩子怎麼學職業英文最有效？", "從身邊的人開始——爸媽、老師、醫生、店員。接著玩猜謎：用英文描述一個職業做什麼，讓孩子猜。這同時練到職業單字和動詞，比單背名詞有用得多。"),
    ]), soft=True)
    + cta("職業、自我介紹這類單元，考試考的是句子不是單字。我們的課堂讓孩子真的用英文介紹自己和家人，講到不用想。")),
  faq_n=7),
})

HUB_CARDS = [
 ("/english-numbers-guide/", "英文數字 1-100", "0 到 100 完整拼法，附 13／30 的分辨方法", "101"),
 ("/months-english/", "月份英文 1-12", "月份、縮寫與天數，in／on 用法一次說清", "12"),
 ("/days-of-week-english/", "星期英文", "七天的縮寫、口語說法與 on Monday 的差別", "7"),
 ("/colors-english-vocabulary/", "顏色英文", "62 個顏色分五組，含深淺說法與拼法差異", "62"),
 ("/fruits-english-vocabulary/", "水果英文", "101 種水果，含芭樂、蓮霧、釋迦等台灣水果", "101"),
 ("/body-parts-english/", "身體部位英文", "43 個部位，含 teeth／feet 不規則複數", "43"),
 ("/countries-english/", "國家英文", "80 國名稱與國籍形容詞，the 什麼時候加", "80"),
 ("/jobs-english/", "職業英文", "108 種工作，a／an 的選擇與問職業的說法", "108"),
 ("/animals-english-vocabulary/", "動物英文", "常見動物中英對照，依類別分組", "41"),
 ("/time-english/", "時間英文", "幾點幾分 43 種說法、a.m.／p.m. 寫法與 83 個時間單字", "43"),
 ("/weather-english/", "天氣英文", "105 個天氣單字，颱風、寒流、梅雨怎麼說，附句型與文法", "105"),
 ("/food-english/", "食物英文", "335 個食物單字，台灣小吃 58 道、早餐店點餐與介紹一道菜", "335"),
 ("/sports-english/", "運動英文", "120 個運動單字，球類、play／do／go 規則與運動會說法", "120"),
 ("/feelings-english/", "情緒英文", "72 個心情與感覺形容詞，bored／boring 差別與說心情的句型", "72"),
 ("/school-grades-english/", "年級英文", "台灣、美國、英國年級與年齡對照，國一是 7th grade", "20"),
 ("/moe-1200-words-guide/", "教育部 1200 單字", "108 課綱附錄五完整字表，可線上核對", "1211"),
 ("/moe-2000-words-guide/", "國中 2000 單字", "國中必備字表，程度約 CEFR B1", "2000"),
 ("/kk-phonetic-chart/", "KK 音標表", "41 個音標符號，每個字可點聽發音", "41"),
]

def hub_page():
    cards = "".join(
      f'<a class="hubcard" href="{h}"><span class="hc-n">{n}</span>'
      f'<strong>{t}</strong><span class="hc-d">{d}</span></a>' for h, t, d, n in HUB_CARDS)
    return (
      sec("依主題挑一份字表",
        prose("每一頁都是完整對照表，不是節錄；主題字表的每個英文字旁邊都有喇叭可以點開聽發音，"
              "表格也都有可以直接存下來或列印的圖片版。")
        + f'<div class="hubgrid reveal">{cards}</div>')
      + sec("背單字為什麼常常沒用",
        prose("台灣孩子的單字量通常不差，問題出在<strong>只記得中文意思，不知道怎麼用</strong>。"
              "「背過」和「會用」中間差了三件事：發音、詞性、搭配。",
              "<strong>發音</strong>——念不出來的字，聽力考試聽到也認不出來。這也是這裡每個字都配音檔的原因。<br>"
              "<strong>詞性</strong>——知道 beautiful 是「美麗的」不夠，要知道它是形容詞，所以不能說 She beautiful。<br>"
              "<strong>搭配</strong>——make a decision 不是 do a decision。母語者記的是整組詞，不是單字。",
              "所以這些字表的用法不是「從頭背到尾」，而是<strong>挑一組主題，用它造五個句子</strong>。"
              "五個句子花的時間比背五十個字少，效果卻大得多。"), soft=True)
      + sec("一份字表怎麼用才有效",
        prose("<strong>一、先聽再看。</strong>點喇叭聽過一遍再看拼法，順序反過來會讓孩子用中文的發音習慣去猜英文。",
              "<strong>二、分組不分量。</strong>一次處理一個主題（顏色、水果），不要一次十個主題。"
              "同一類的字在腦中會互相牽連，記得比較牢。",
              "<strong>三、印出來貼起來。</strong>每一頁都有圖片版的對照表，貼在書桌前或冰箱上，"
              "每天經過看一眼的效果，勝過一週坐下來背一次。",
              "<strong>四、用它造句。</strong>這是唯一真正把字從「認得」推到「會用」的一步。"))
      + sec("背單字常見問題", faq([
        ("孩子一天該背幾個單字？", "比起數量，更重要的是重複的次數。國小中年級一天 5 到 8 個、並且隔天再看一次，"
          "遠比一天 30 個、之後再也不看有效。單字是靠反覆遇到記住的，不是靠一次背完。"),
        ("要先背教育部的字表還是主題字表？", "兩個一起。教育部 1200／2000 字表是考試範圍，主題字表是生活會用到的。"
          "先從主題字表建立成就感和語感，再用教育部字表確認範圍有沒有漏。"),
        ("單字書和線上字表哪個好？", "差別不在載體，在有沒有發音和能不能反覆。線上字表的優勢是可以點聽、可以搜尋；"
          "紙本的優勢是可以貼起來天天看。最好的做法是線上學、印出來複習。"),
        ("背了就忘怎麼辦？", "這是正常的。記憶需要在快忘記的時候被提取一次才會變長期記憶。"
          "實務做法是「隔天、隔三天、隔一週」各看一次，三次之後大多數字就穩定了。"),
        ("要不要用 App 背單字？", "可以，但 App 最擅長的是「提醒你複習」，不是「教你用」。"
          "用 App 維持每天接觸，用造句和對話把字變成能用的——兩件事要分開做。"),
        ("孩子只記中文意思算會了嗎？", "不算。真正的檢查方式是反過來：給中文，孩子能不能說出英文並唸對；"
          "以及能不能用這個字講一個句子。只認得中文，考試遇到閱讀和寫作還是用不出來。"),
      ]), soft=True)
      + cta("字表給的是範圍，真正的差別在有沒有人聽孩子把這些字用出來。我們的小班課每堂都要開口，美籍老師當場糾正。"))

PAGES["english-vocabulary-by-topic"] = dict(
  target="英文單字", index=8.09,
  h1="英文單字主題字表總整理：15 份完整對照表，每個字都能點聽發音",
  title="英文單字主題總整理：15份完整字表，可聽發音與列印｜埃森美語",
  desc="英文單字主題字表總整理：數字、時間、月份、星期、天氣、顏色、水果、食物、身體部位、國家、職業、動物，加上教育部 1200／2000 字表與 KK 音標表，共 15 份完整對照表。每個英文字可點聽發音，每份都有可列印的圖片版。",
  hero="市面上的單字表大多是節錄，而且沒有發音。這裡的 15 份都是完整表，每個英文字旁邊都能點開聽，也都能直接存成圖片印出來。下面先挑主題，後面講怎麼用才不會背了就忘。",
  body=hub_page,
  faq_n=6)

PAGES["english-abbreviations-guide"] = dict(
  target="英文縮寫", index=11.99,
  h1="英文縮寫大全：etc.、e.g.、i.e. 怎麼用＋74 個常用縮寫的意思與全名",
  title="英文縮寫大全：etc.、e.g.、i.e. 用法＋74 個常用縮寫意思查詢｜埃森美語",
  desc="英文縮寫完整對照表，收錄 74 個常用縮寫的中文意思與英文全名，分日常書寫、網路訊息、學校考試、商業職場與單位五組；並說明 e.g. 與 i.e. 的差別、縮寫要不要加句點，以及月份與星期縮寫的完整規則。",
  hero="英文縮寫最惱人的地方是：看得到卻查不到。e.g. 和 i.e. 差在哪、etc. 前面要不要加 and、LOL 到底能不能對長輩用——下面這份表把 74 個常見縮寫的意思和<strong>英文全名</strong>都列出來，知道全名就不會再用錯。",
  body=lambda: (
    sec("英文縮寫對照表（74 個）",
      prose("第三欄是<strong>英文全名</strong>——這一欄才是關鍵。知道 e.g. 來自 exempli gratia（for example）、"
            "i.e. 來自 id est（that is），就不會再混用。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA["abbrev"]],
                ["縮寫", "中文意思", "英文全名／說明"]))
    + sec("e.g. 和 i.e. 到底差在哪",
      prose("這是英文縮寫裡最常用錯的一組，連母語者都會錯。",
        "<strong>e.g. = for example（舉例）</strong>，後面接的是<em>其中幾個例子</em>，不是全部。<br>"
        "<em>I like citrus fruits, e.g. oranges and lemons.</em>（還有其他柑橘類，只是舉兩個）",
        "<strong>i.e. = that is（也就是說）</strong>，後面接的是<em>把前面說完整</em>，等於重講一次。<br>"
        "<em>I like citrus fruits, i.e. oranges and lemons.</em>（我喜歡的柑橘類就只有這兩種）",
        "記法：<strong>e</strong>.g. 的 e 想成 <strong>e</strong>xample，<strong>i</strong>.e. 的 i 想成 <strong>i</strong>n other words。"
        "兩者在正式英文中後面都要加逗號，而且都保留句點。"), soft=True)
    + sec("縮寫要不要加句點？",
      prose("規則不複雜，但美式與英式不同：",
        "<strong>截去字尾的縮寫要加句點</strong>：Prof.（Professor）、etc.（et cetera）、approx.（approximately）、Jan.（January）。"
        "因為後面還有字母被省略。<br>"
        "<strong>頭尾都保留的縮寫，英式不加、美式加</strong>：Mr／Mr.、Dr／Dr.、St／St.。台灣教科書多從英式，多益等美系考試用美式。<br>"
        "<strong>首字母縮寫（每個字母唸出來或當成字唸）不加句點</strong>：NASA、UNESCO、ASAP、FYI、CEO。",
        "一個常見錯誤：<strong>etc. 前面不加 and</strong>。et cetera 的 et 本身就是 and，寫 and etc. 等於講了兩次。"))
    + sec("月份、星期與單位的縮寫",
      prose("這三組有自己的固定規則，也是查詢量最高的幾個：",
        "<strong>月份</strong>取前三個字母加句點，只有 May 不縮寫；September 兩種都通行（Sep./Sept.）。完整表在 "
        "<a href=\"/months-english/\">月份英文</a>。<br>"
        "<strong>星期</strong>同樣取前三字母：Mon.、Tue.（或 Tues.）、Wed.、Thu.（或 Thurs.）、Fri.、Sat.、Sun.。"
        "完整表在 <a href=\"/days-of-week-english/\">星期英文</a>。<br>"
        "<strong>單位</strong>一律不加句點也不加複數 s：5 kg（不是 5 kgs.）、10 cm、3 L。這是國際單位制的規定。",
        "名字縮寫（initials）則是取每個名字的第一個字母大寫加句點：John Ronald Reuel Tolkien → <strong>J. R. R. Tolkien</strong>。"), soft=True)
    + sec("英文縮寫有三種：Abbreviation、Acronym、Initialism",
      prose("英文把「縮寫」分成三類，差別在<strong>怎麼組成、怎麼唸</strong>。分得清楚，就知道該不該加句點、該唸成字還是逐字母唸。")
      + tbl([["Abbreviation（截短縮寫）","把一個字截短，字尾通常加句點","照原字唸","Dr.（Doctor）、Jan.（January）、etc.（et cetera）"],
             ["Acronym（首字母組合詞）","取每個字的首字母，組成能發音的新字","當成一個字唸","NASA、UNESCO、laser、scuba"],
             ["Initialism（首字母縮略詞）","取每個字的首字母，但拼不出音節","一個字母一個字母唸","FBI、CEO、DIY、ATM、FYI"]],
            ["類型", "怎麼組成", "怎麼唸", "例子"])
      + prose("後兩類都是「首字母縮寫」，分界不是規則而是<strong>能不能唸得出來</strong>：",
        "<strong>拼得出音節的唸成一個字</strong>（acronym）：NASA /ˈnæsə/、NATO /ˈneɪtoʊ/、"
        "UNESCO、ASAP（也有人逐字母唸）、SCUBA、laser——這些字母組合剛好構成可發音的音節。<br>"
        "<strong>拼不出音節的逐字母唸</strong>（initialism）：FBI /ˌɛf biː ˈaɪ/、CEO、DIY、ATM、USB、"
        "FAQ——連續子音沒辦法成音節，只能一個一個唸。",
        "判斷法很簡單：<strong>試著把它當成一個字唸唸看</strong>。唸得順就是 acronym，卡住就逐字母唸。"
        "少數兩種都可以：ASAP、FAQ 在不同地區習慣不同，都不算錯。"), soft=True)
    + sec("網路縮寫什麼場合能用",
      prose("這是家長最常問的一題。簡單的分界線：<strong>看對象，不看場合的正式程度</strong>。",
        "<strong>朋友之間的訊息</strong>：LOL、BTW、TBH、JK 都沒問題。<br>"
        "<strong>寫給老師、主管或客戶</strong>：FYI、ASAP、ETA 可以（這些在職場是標準用語）；"
        "LOL、OMG、JK 不要。<br>"
        "<strong>作文與正式書信</strong>：網路縮寫一律不要，連 e.g. 和 etc. 在很正式的文章裡也建議寫全。",
        "考試更嚴格：<strong>英檢與學測作文用網路縮寫會被視為錯誤</strong>。教孩子時把這條線講清楚比禁止有效——"
        "他知道什麼時候能用，才不會在該正式的時候用錯。"))
    + sec("英文縮寫常見問題", faq([
      ("e.g. 和 i.e. 差在哪？", "e.g. 是 for example，後面接其中幾個例子；i.e. 是 that is，後面把前面那句說完整。"
        "記法：e 想成 example，i 想成 in other words。兩個後面在正式英文裡都加逗號。"),
      ("etc. 前面要加 and 嗎？", "不要。etc. 是 et cetera，et 本身就是 and，寫 and etc. 等於說了兩次 and。"
        "另外 etc. 只用在列舉事物，列舉「人」時用 et al.。"),
      ("縮寫要不要加句點？", "截掉字尾的要加（Prof.、approx.、Jan.）；首字母縮寫不加（ASAP、CEO、NASA）；"
        "Mr、Dr 這類頭尾都在的，英式不加、美式加。台灣教科書多從英式。"),
      ("ASAP 可以對主管用嗎？", "可以，ASAP、FYI、ETA 在職場是標準用語，不算不禮貌。要避開的是 LOL、OMG、JK 這類"
        "純社交用語。真正的分界是對象，不是縮寫本身。"),
      ("名字縮寫怎麼寫？", "取每個名字的第一個字母大寫加句點，中間空一格：J. R. R. Tolkien。"
        "台灣的護照英文姓名若要縮寫，一般保留姓氏全名、名字縮寫，例如 Wang, C. H."),
      ("英文縮寫怎麼打？大寫、句點、空格的規則", "分三種：首字母縮寫<strong>全大寫、不加句點</strong>（ASAP、FYI、CEO）；"
        "截短的縮寫<strong>保留原字的大小寫、字尾加句點</strong>（Dr.、Jan.、etc.）；名字縮寫<strong>每個字母大寫加句點、中間空一格</strong>"
        "（J. K. Rowling）。訊息裡的網路縮寫可以全小寫（lol、btw），但寫給老師或主管時仍用大寫。"),
      ("「無所謂」的英文縮寫是什麼？", "最接近的是 <strong>IDC</strong>（I don't care，我不在乎）和 <strong>IDM</strong>（I don't mind，我不介意）；"
        "「隨便」則是 <strong>w/e</strong>（whatever）。注意語氣：IDC 聽起來冷淡甚至不耐煩，對朋友以外的人用 IDM 或直接說 "
        "<em>Either is fine.</em> 比較安全。"),
      ("作文可以用縮寫嗎？", "英檢與學測作文建議不要。e.g.、etc. 在一般文章可以，但在正式作文裡寫成 for example、and so on 更安全；"
        "網路縮寫一律會被視為錯誤。"),
    ]), soft=True)
    + cta("縮寫這種東西，查得到意思不代表用得對——用錯場合比不會用更尷尬。我們的課堂會教孩子分辨什麼時候能用、什麼時候不行。")),
  faq_n=6)

PAGES["thank-you-english"] = dict(
  target="謝謝英文", index=2.16,
  h1="謝謝的英文怎麼說？30 種說法、回應方式與 Thank you for 的用法",
  title="謝謝英文30種說法與回應方式｜埃森美語",
  desc="謝謝英文完整對照表：日常口語、正式書面、回應別人道謝的說法，共 30 種，每一句都標明適用場合；"
       "並說明 Thank you for 後面要接 -ing 還是名詞、You're welcome 之外還能怎麼回，以及 Thanks in advance 什麼時候別用。",
  hero="Thank you 大家都會，問題是<strong>只會這一句</strong>。英文裡道謝的輕重差別很細：對同學說 Thank you very much 會顯得客套，寫 email 只寫 Thanks 又太隨便。下面 30 種說法都標了適用場合，挑對比說多更重要。",
  body=lambda: (
    sec("謝謝英文對照表（30 種）",
      prose("第三欄是<strong>什麼時候用</strong>——這才是真正決定該說哪一句的依據。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA["thanks"]],
                ["英文", "中文", "什麼時候用"]))
    + sec("Thank you for 後面要接什麼",
      prose("這是最常錯的文法點。<strong>for 是介系詞，後面只能接名詞或動名詞（-ing）</strong>，不能接原形動詞：",
        "✅ Thank you for <strong>your help</strong>.（名詞）<br>"
        "✅ Thank you for <strong>helping</strong> me.（動名詞）<br>"
        "❌ Thank you for <s>help</s> me.（原形動詞——錯）",
        "另一個常見錯誤是把 thank 當名詞用：<strong>Thanks 一定有 s</strong>（它是 thanks 的縮略，本來就是複數），"
        "沒有 <s>Thank</s> 這種單獨用法。"), soft=True)
    + sec("別人謝你，除了 You're welcome 還能說什麼",
      prose("台灣學生幾乎只會 You're welcome，但母語者日常更常用短一點的：<strong>No problem</strong>、"
        "<strong>No worries</strong>、<strong>Sure</strong>、<strong>Anytime</strong>。",
        "服務場合（店員、櫃檯、服務生）最常用 <strong>My pleasure</strong>——它比 You're welcome 更禮貌，"
        "在飯店和餐廳幾乎是標準答案。",
        "⚠️ 一個小陷阱：<strong>Thanks in advance</strong>（先謝謝你）在英文裡有時會被讀成「我已經當你會答應了」，"
        "帶點壓力。寫信給不熟的人時，用 <em>Thank you for considering this</em> 或 <em>I'd really appreciate your help</em> 更安全。"))
    + sec("謝謝英文常見問題", faq([
      ("Thanks 和 Thank you 差在哪？", "Thanks 較輕鬆、口語，用於朋友同學；Thank you 通用，任何場合都不會出錯；"
        "Thank you very much 最正式。寫 email 給老師或主管，用 Thank you 起跳。"),
      ("Thank you for 後面可以接原形動詞嗎？", "不行。for 是介系詞，後面接名詞或動名詞：Thank you for your help／"
        "Thank you for helping me。接原形動詞是台灣學生最常見的錯誤之一。"),
      ("回「不客氣」只能說 You're welcome 嗎？", "不是，母語者日常更常用 No problem、No worries、Sure、Anytime。"
        "服務場合用 My pleasure 最得體。You're welcome 不算錯，只是聽起來比較正式。"),
      ("Cheers 是謝謝的意思嗎？", "在英式英語裡是。Cheers 同時能表示「謝了」「再見」和舉杯敬酒，看場合判斷。"
        "美式英語裡主要只有敬酒的意思，拿來道謝會讓人愣一下。"),
      ("寫 email 道謝該用哪一句？", "開頭用 Thank you for your email／Thanks for getting back to me；"
        "結尾用 Thank you for your help／Thank you for your time。想簡短一點，Many thanks 也很常見。"),
      ("孩子怎麼練這些說法？", "不要一次背三十句。先挑三句——一句對同學（Thanks）、一句對老師（Thank you）、"
        "一句回應（No problem）——用到變成反射動作，再加下一組。"),
    ]), soft=True)
    + cta("道謝、道歉、請求這種每天都會用到的句子，最怕只認得字、開口卡住。我們的課堂每堂都有真實情境的對話練習。")),
  faq_n=6)

PAGES["cheer-up-english"] = dict(
  target="加油英文", index=1.16,
  h1="「加油」的英文怎麼說？21 種說法，看場合挑對那一句",
  title="加油英文怎麼說？21種說法：考試前、比賽中、撐下去的差別｜埃森美語",
  desc="「加油」的英文沒有單一對應說法，要看場合：考試前用 Good luck、比賽場邊喊 Come on、"
       "過程中撐住用 Hang in there、對方已經很努力時用 Take your time。21 種說法分四組對照，"
       "並說明 Break a leg 為什麼不能用在考試前——美籍持證教師整理。",
  hero="這是中翻英最難的一個詞，因為<strong>英文裡沒有一個字等於「加油」</strong>。中文的加油可以是祝好運、可以是催快一點、也可以是叫人撐住——英文會依情境用完全不同的句子。挑錯了會很奇怪，下面按場合分好。",
  body=lambda: (
    sec("加油英文對照表（21 種）",
      prose("先看<strong>場合</strong>再挑句子。同一句「加油」，考試前和比賽中用的英文完全不同。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA["cheer"]],
                ["英文", "中文", "備註"]))
    + sec("為什麼沒有一個字等於「加油」",
      prose("中文的「加油」字面是往引擎裡加燃料，用來泛指一切鼓勵。英文把這件事拆成<strong>四種不同的意思</strong>，"
        "各有各的說法：",
        "<strong>事情還沒開始</strong> → 祝好運：Good luck!<br>"
        "<strong>正在進行、在場邊</strong> → 催促與助威：Come on! / Go!<br>"
        "<strong>進行中、很辛苦</strong> → 叫對方撐住：Hang in there! / Keep going!<br>"
        "<strong>對方已經很努力</strong> → 肯定而非催促：You're doing great. / Take your time.",
        "最後一種台灣學生最少用，卻最常是中文「加油」真正的意思。對一個已經很累的人喊 Come on，"
        "在英文裡聽起來像在嫌他慢。"), soft=True)
    + sec("Break a leg 千萬別用錯",
      prose("<strong>Break a leg</strong> 是「祝演出順利」，只用在<strong>上台表演之前</strong>——戲劇、音樂會、舞蹈。"
        "它來自劇場迷信：直接說 good luck 會帶來厄運，所以反著講。",
        "⚠️ <strong>不要用在考試、比賽或面試前</strong>。對要去考試的人說 Break a leg，"
        "母語者會覺得你用錯了場合，甚至像在開玩笑。考試前就用最單純的 <strong>Good luck!</strong>",
        "另一個容易誤用的是 <strong>Fight!</strong>——那是韓劇裡的用法（화이팅），不是英文。"
        "英語母語者聽到 Fight 只會想到打架。"))
    + sec("加油英文常見問題", faq([
      ("「加油」的英文到底是什麼？", "沒有單一答案，看場合。考試前 Good luck；比賽場邊 Come on／Go；"
        "過程中撐住 Hang in there／Keep going；對方已經很努力時 You're doing great。挑錯場合會很奇怪。"),
      ("可以說 Add oil 嗎？", "Add oil 已被牛津英語詞典收錄為源自香港的用法，英語圈也有人看得懂，"
        "但在台灣以外的日常對話裡仍然少見。想被聽懂，還是用 You've got this 或 Good luck 最安全。"),
      ("Fighting 是英文嗎？", "不是英文的用法。화이팅／Fighting 來自韓語，英語母語者聽到 Fight 只會想到打架。"
        "要表達同樣的意思，用 You can do it 或 Let's go。"),
      ("Break a leg 可以用在考試前嗎？", "不行。它專指上台表演之前——戲劇、音樂會、舞蹈。用在考試或面試前會顯得用錯場合。"
        "考試前說 Good luck 就好。"),
      ("Good luck 和 You've got this 差在哪？", "Good luck 把結果交給運氣；You've got this 是說「你有這個能力」，"
        "肯定的是對方本身。鼓勵準備充分的人，後者更有力量。"),
      ("怎麼教孩子挑對句子？", "給他三個場景就夠：考試前、比賽中、很累的時候。每個場景配一句，"
        "先會用再擴充。一次背二十一句，結果是每一句都不敢用。"),
    ]), soft=True)
    + cta("鼓勵、安慰、道賀這種話，說不出口不是因為單字不夠，是因為沒在真實對話裡練過。我們的小班課每堂都要開口。")),
  faq_n=6)

def practice_cards(rows):
    cards = "".join(
      f'<a class="hubcard" href="{h}"><span class="hc-n">{n}</span>'
      f'<strong>{t}</strong><span class="hc-d">{d}</span></a>' for h, t, d, n in rows)
    return f'<div class="hubgrid reveal">{cards}</div>'

SKILL_FAQ_TAIL = ("我們的小班課每堂都要開口，美籍老師當場糾正——"
                  "這是任何線上教材都補不上的一環。")

PAGES["english-listening-practice"] = dict(
  target="英文聽力", index=1.42,
  h1="英文聽力怎麼練？從聽不懂到跟得上的四個階段（附 27 頁免費練習）",
  title="英文聽力練習：四個階段方法＋27頁免費線上題庫與音檔｜埃森美語",
  desc="英文聽力練習完整方法：為什麼單字都會卻聽不懂、跟讀（shadowing）怎麼做才有效、"
       "連音與弱化如何拆解，以及依程度分級的 27 頁免費線上聽力練習，每一頁都附音檔與逐字稿。",
  hero="「每個字我都認得，連起來就聽不懂」——這是台灣學生最普遍的英文問題，而且它<strong>不是單字量的問題</strong>。"
       "聽不懂多半來自三件事：長短母音沒分開、字尾被吞掉、以及母語者會把字黏在一起。下面先講方法，後面有依程度分好的免費練習。",
  body=lambda: (
    sec("為什麼字都會，還是聽不懂",
      prose("閱讀和聽力用的是兩套不同的能力。閱讀時你可以停下來、回頭看；聽力是<strong>單向而且不等人</strong>的。"
            "三個真正的卡點：",
            "<strong>一、音沒有分開。</strong>ship 和 sheep 在腦中是同一個音，聽到時就得靠上下文猜——猜錯就整句崩掉。"
            "這一關屬於發音，不是聽力：<a href=\"/ship-or-sheep-english-vowels/\">母音辨識練習</a>。",
            "<strong>二、字尾聽不到。</strong>-s 和 -ed 在口語中很輕，但它們承載單複數與時態。聽不到就判斷不出「他做過」還是「他要做」："
            "<a href=\"/plural-s-past-ed-pronunciation/\">字尾 -s 與 -ed 練習</a>。",
            "<strong>三、字被黏在一起。</strong>母語者說 pick it up 聽起來像 pi-ki-tup。這不是說得快，是<strong>連音</strong>——"
            "規則整理在 <a href=\"/english-pronunciation/\">英文發音完整指南</a>。"))
    + sec("聽起來像什麼、其實是什麼：12 個最常聽錯的地方",
      prose("這些不是說話快，是母語者<strong>固定的省略與連音</strong>。認得它們之後，很多「聽不懂」會直接消失。")
      + tbl([["wanna","want to","想要","I wanna go."],["gonna","going to","將要","It's gonna rain."],
             ["gotta","got to / have got to","必須","I gotta go."],["lemme","let me","讓我","Lemme see."],
             ["dunno","don't know","不知道","I dunno."],["kinda","kind of","有點","It's kinda cold."],
             ["cuz / 'cause","because","因為","'Cause I'm tired."],["watcha","what are you / what do you","你在…","Watcha doing?"],
             ["thir-TEEN","thirteen（重音在後）","13","She's thirteen."],["THIR-ty","thirty（重音在前）","30","She's thirty."],
             ["can（弱讀 /kən/）","can","可以","I can /kən/ swim."],["CAN'T（重讀）","can't","不可以","I CAN'T swim."]],
            ["聽起來像", "其實是", "意思", "例句"]))
    + sec("跟讀：唯一真正有效的練法",
      prose("<strong>跟讀（shadowing）</strong>是聽力訓練裡少數有明確證據的方法，做法簡單但細節決定成敗：",
            "<strong>1. 挑對材料。</strong>選你能聽懂七、八成的音檔。全聽不懂等於在聽噪音，全聽得懂則沒有訓練效果。",
            "<strong>2. 先不看逐字稿聽一遍。</strong>記下聽不出來的地方。",
            "<strong>3. 看著逐字稿再聽一遍。</strong>這一步會出現最多「啊原來它是這樣唸」的瞬間——那正是連音在哪裡發生。",
            "<strong>4. 原速跟著唸。</strong>重點是模仿<em>節奏和語調</em>，不是把每個字咬清楚。唸不完整沒關係，跟上拍子最重要。",
            "<strong>5. 最後再裸聽一次。</strong>檢查剛才聽不出來的地方現在聽不聽得到。",
            "每天一段五分鐘，勝過週末一次半小時。聽力是靠接觸頻率長出來的。"), soft=True)
    + sec("依程度分級的免費聽力練習（27 頁）",
      prose("每一頁都有音檔、題目與<strong>完整逐字稿</strong>，做完可以立刻對答案。全部免費，不用註冊。")
      + practice_cards([
        ("/starters-listening-practice-part1/","Starters 聽力","劍橋第一級・國小低年級起步","4 頁"),
        ("/movers-listening-practice-part1/","Movers 聽力","劍橋第二級・國小中年級","5 頁"),
        ("/flyers-listening-practice-part1/","Flyers 聽力","劍橋第三級・國小高年級","5 頁"),
        ("/ket-listening-practice-part1/","KET 聽力","CEFR A2・國中程度","5 頁"),
        ("/pet-listening-practice-part1/","PET 聽力","CEFR B1・國中進階","4 頁"),
        ("/fce-listening-practice-part1/","FCE 聽力","CEFR B2・高中程度","4 頁"),
      ]))
    + sec("英文聽力常見問題", faq([
      ("聽力要從幾級開始練？", "從你能聽懂七到八成的那一級開始，不是從你的年級開始。做一頁 Starters 覺得太簡單就往上跳一級，"
        "連續兩頁低於六成就退一級。選對難度比練多久重要。"),
      ("一天要練多久？", "五到十分鐘，但要每天。聽力是接觸頻率的函數，不是總時數的函數——每天五分鐘連續三十天，"
        "效果遠勝於一個週末練三小時。"),
      ("可以用美劇或英文歌練嗎？", "可以當作接觸，但不能取代練習。影集的語速、俚語和背景音對還在建立基礎的孩子太難，"
        "而且看字幕時眼睛會接管耳朵的工作。先用有逐字稿的教材練，再用影集維持興趣。"),
      ("要開字幕嗎？", "分兩階段：第一次聽不要開，記下聽不懂的地方；第二次開著聽，找出「原來是這樣唸」的位置。"
        "全程開字幕等於在練閱讀。"),
      ("聽力進步要多久才看得出來？", "如果卡點在音的辨識，穩定練六到八週通常看得出差別；如果是單字量不足造成的，"
        "會更久。先確認是哪一種——聽不懂的是「沒聽清楚」還是「聽清楚了但不知道意思」。"),
      ("孩子說聽力很無聊怎麼辦？", "多半是難度選錯了。太難會挫折、太簡單會無趣。換一級試試，"
        "並把時間縮到五分鐘——短到他覺得「這很快就結束」，才撐得下去。"),
    ]), soft=True)
    + cta("聽力最難自己檢查的一點是：你不知道自己漏聽了什麼。" + SKILL_FAQ_TAIL)),
  faq_n=6)

PAGES["english-reading-practice"] = dict(
  target="英文閱讀", index=1.60,
  h1="英文閱讀怎麼練？從逐字翻譯到讀得順的方法（附 30 頁免費練習）",
  title="英文閱讀練習：擺脫逐字翻譯的方法＋30頁免費線上題庫｜埃森美語",
  desc="英文閱讀練習方法：為什麼逐字翻譯會讓閱讀卡住、猜字的三個線索、略讀與尋讀怎麼分，"
       "以及依程度分級的 30 頁免費線上閱讀練習，每題附中文解析。",
  hero="讀英文時在心裡默默翻成中文，是台灣學生最普遍的閱讀習慣——也是速度上不去的主因。"
       "<strong>閱讀的目標不是翻譯，是理解。</strong>下面講怎麼把這個習慣換掉，後面有依程度分好的免費練習。",
  body=lambda: (
    sec("逐字翻譯為什麼會卡住",
      prose("逐字翻譯有三個代價：<strong>慢</strong>（每個字都要轉一次）、<strong>容易錯</strong>"
            "（英文的語序和中文不同，逐字換過來常常意思跑掉）、以及<strong>撐不到句尾</strong>"
            "（翻到後面時前面已經忘了）。",
            "換掉它的方法不是「叫自己不要翻譯」，而是<strong>讓速度快到來不及翻譯</strong>：挑簡單一級的材料，"
            "規定自己不准回頭看，讀完再檢查理解了多少。一開始會覺得抓不牢，兩三週後就會發現不翻譯反而懂得更多。"))
    + sec("遇到生字時的三個線索",
      prose("讀文章時查每一個生字，等於把閱讀變成查字典。先用線索猜，猜不到再查：",
            "<strong>一、上下文。</strong>前後句通常會解釋或舉例。看到 <em>The soil was arid — nothing had grown "
            "there for years.</em> 就知道 arid 和「乾」有關。",
            "<strong>二、字首字根。</strong><em>un-</em>（不）、<em>re-</em>（再）、<em>-less</em>（沒有）、"
            "<em>-ful</em>（充滿）。認得幾十個字根，生字量會直接減半。",
            "<strong>三、詞性。</strong>就算不知道意思，從位置也能判斷它是名詞、動詞還是形容詞——"
            "光是這個就常常足以答對題目。"), soft=True)
    + sec("認得這 14 個字首字尾，生字量直接減半",
      prose("英文單字有一大半是「字首＋字根＋字尾」拼出來的。不用背字根，先認得最常見的字首字尾就夠用。")
      + tbl([["un-","不、相反","unhappy, unable, unlock"],["re-","再、回","redo, return, rewrite"],
             ["pre-","之前","preview, prepay, preschool"],["dis-","不、相反","dislike, disagree, disappear"],
             ["mis-","錯誤地","mistake, misread, misunderstand"],["im- / in-","不","impossible, incorrect, informal"],
             ["over-","過度","overeat, oversleep, overweight"],["-ful","充滿…的","helpful, careful, beautiful"],
             ["-less","沒有…的","careless, useless, homeless"],["-er / -or","做…的人","teacher, worker, actor"],
             ["-tion / -sion","（動詞變名詞）","action, decision, education"],["-ly","（形容詞變副詞）","quickly, slowly, carefully"],
             ["-able","能夠…的","readable, comfortable, washable"],["-ment","（動詞變名詞）","movement, agreement, payment"]],
            ["字首／字尾", "意思", "例字"]))
    + sec("略讀與尋讀：考試時真正在用的兩種讀法",
      prose("<strong>略讀（skimming）</strong>是快速看過抓大意——先看標題、每段第一句和最後一句。"
            "用在「這篇在講什麼」這類題目。",
            "<strong>尋讀（scanning）</strong>是帶著問題去找特定資訊，眼睛掃過去找關鍵字，不讀其他部分。"
            "用在「文中提到哪一年」這類題目。",
            "考試的正確順序是：<strong>先讀題目，再回頭尋讀</strong>。從頭逐句精讀整篇再看題目，時間一定不夠。"))
    + sec("依程度分級的免費閱讀練習（30 頁）",
      prose("劍橋的閱讀與寫作是同一份考卷，所以前四級的練習是合併的；PET 有獨立的閱讀練習。每題附中文解析。")
      + practice_cards([
        ("/starters-rw-practice-part1/","Starters 閱讀與寫作","劍橋第一級・看圖選字起步","5 頁"),
        ("/movers-rw-practice-part1/","Movers 閱讀與寫作","劍橋第二級","6 頁"),
        ("/flyers-rw-practice-part1/","Flyers 閱讀與寫作","劍橋第三級","6 頁"),
        ("/ket-rw-practice-part1/","KET 閱讀與寫作","CEFR A2・含選字填空","7 頁"),
        ("/pet-reading-practice-part1/","PET 閱讀","CEFR B1・獨立閱讀卷","6 頁"),
        ("/a2-vocabulary-practice/","A2 單字情境練習","讀不懂常常是字不夠","64 題"),
      ]))
    + sec("英文閱讀常見問題", faq([
      ("讀英文一定要查每個生字嗎？", "不要。一頁生字超過一成就代表材料太難，該換簡單一級的。"
        "生字在一成以內時，先用上下文和字根猜，讀完再挑三到五個真正重要的查——查得少反而記得牢。"),
      ("怎麼擺脫逐字翻譯的習慣？", "挑簡單一級的材料，規定自己不准回頭看、不准查字典，讀完再檢查理解多少。"
        "把速度逼快到來不及翻譯，習慣兩三週就會鬆動。"),
      ("孩子讀完都說看懂，一問就答不出來？", "那是「認得字」不是「理解」。讀完請他用中文講一遍在說什麼，"
        "講不出來就代表只是眼睛掃過去。用有題目的練習比純閱讀更能逼出理解。"),
      ("英文閱讀一天要讀多久？", "每天一篇短的，勝過一週一篇長的。國小階段一次十分鐘就夠，"
        "重點是形成習慣而不是累積字數。"),
      ("繪本和分級讀本哪個好？", "看階段。剛起步用繪本，圖片本身就是理解的支架；能讀完整句之後換分級讀本，"
        "它的難度梯度比較可控。可以參考我們的英文繪本選書指南。"),
      ("考試時閱讀來不及寫完怎麼辦？", "多半是讀法錯了。先讀題目再回頭尋讀，不要從頭精讀整篇。"
        "略讀抓大意、尋讀找細節，這兩招練熟通常就夠用了。"),
    ]), soft=True)
    + cta("閱讀真正的難關是「以為看懂了」。" + SKILL_FAQ_TAIL)),
  faq_n=6)

PAGES["english-speaking-practice"] = dict(
  target="英文口說", index=1.23,
  h1="英文口說怎麼練？不用找人對話也能開口的方法（附 6 場完整對話逐字稿）",
  title="英文口說練習：一個人也能練的方法＋6場完整對話逐字稿｜埃森美語",
  desc="英文口說練習方法：為什麼台灣學生「會寫不會說」、一個人怎麼練口說（自問自答、錄音回聽、"
       "跟讀）、以及劍橋各級口說考什麼——附六場完整對話逐字稿與中文對照，全部免費。",
  hero="會寫不會說，是台灣英語教育最典型的產出。原因不神秘：<strong>口說是唯一一個沒被考試逼著練的技能</strong>。"
       "好消息是它也最容易自己練——下面三個方法都不需要對象，最後有六場完整對話逐字稿可以直接跟著唸。",
  body=lambda: (
    sec("為什麼會寫卻說不出口",
      prose("寫作可以停下來想、可以改；口說必須<strong>即時產出</strong>。這中間差的是「提取速度」——"
            "字就在腦中，但拿不出來。",
            "第二個原因是<strong>怕錯</strong>。孩子在課堂上被糾正過幾次之後，會選擇不開口——沉默的成本看起來比說錯低。"
            "這也是為什麼在家練有價值：沒有人在看。",
            "第三個是<strong>沒有句子模板</strong>。母語者講話靠的是成組的固定說法，不是現場組裝文法。"
            "背十個能立刻用的句型，比背一百個單字更能讓孩子開口。"))
    + sec("一個人也能做的三種練習",
      prose("<strong>一、自問自答。</strong>拿一個題目——今天做了什麼、最喜歡哪個季節、介紹你的家人——"
            "用英文回答三十秒。講不下去就停，把卡住的地方記下來，查完再講一次。這正是劍橋口說 Part 1 的題型。",
            "<strong>二、錄音回聽。</strong>最有效也最少人做。錄三十秒自己聽一遍，你會立刻聽出自己的問題——"
            "速度太快、字尾吞掉、同一個連接詞用了五次。孩子聽自己的錄音，比大人糾正十次更有用。",
            "<strong>三、跟讀逐字稿。</strong>拿一段有逐字稿的對話，原速跟著唸，模仿節奏和語調。"
            "這同時練到發音、連音與流暢度——做法和聽力的跟讀相同，只是重點放在產出。"), soft=True)
    + sec("十個馬上能開口的句型",
      prose("母語者講話靠的是成組的固定說法。這十個句型能撐起大部分日常對話與劍橋口說 Part 1 的題目，先練到不用想。")
      + tbl([["My name is … and I'm … years old.","自我介紹","My name is Amy and I'm ten years old."],
             ["I like … because …","說喜好＋理由","I like dogs because they're friendly."],
             ["I don't really like …","說不喜歡（委婉）","I don't really like math."],
             ["My favorite … is …","最喜歡的","My favorite subject is art."],
             ["I usually … on …","說習慣","I usually play basketball on Saturdays."],
             ["Yesterday I … / Last weekend I …","說過去的事","Yesterday I went to the park."],
             ["I'm going to … / I want to …","說計畫","I'm going to visit my grandma."],
             ["There is / There are …","描述場景（口說看圖題）","There are three children in the picture."],
             ["I think … is better because …","比較與意見","I think summer is better because we can swim."],
             ["Can you say that again, please?","沒聽懂時（比沉默好一百倍）","Sorry, can you say that again, please?"]],
            ["句型", "用途", "例句"]))
    + sec("劍橋各級口說考什麼（附完整逐字稿）",
      prose("六場練習都附<strong>整場對話的逐字稿與中文對照</strong>，可以直接當跟讀材料用，也能看出各級的難度差在哪。")
      + practice_cards([
        ("/starters-speaking-practice/","Starters 口說","看圖回答・國小低年級起步","逐字稿"),
        ("/movers-speaking-practice/","Movers 口說","看圖說故事","逐字稿"),
        ("/flyers-speaking-practice/","Flyers 口說","找不同・描述圖片","逐字稿"),
        ("/ket-speaking-practice/","KET 口說","CEFR A2・個人問答與配對","逐字稿"),
        ("/pet-speaking-practice/","PET 口說","CEFR B1・討論與長回答","逐字稿"),
        ("/fce-speaking-practice/","FCE 口說","CEFR B2・申論與合作任務","逐字稿"),
      ]))
    + sec("英文口說常見問題", faq([
      ("在家沒有人對話，口說能練嗎？", "能，而且最該先在家練。自問自答、錄音回聽、跟讀逐字稿三種都不需要對象，"
        "練的是提取速度和流暢度。找人對話是驗收，不是起點。"),
      ("孩子怕說錯不敢開口怎麼辦？", "先把「錯」的成本降到零——在家練習時完全不糾正，只計時和錄音。"
        "等他願意開口了，再挑一兩個最影響理解的錯誤處理。一次糾正太多，下次就不講了。"),
      ("口說要先把文法學好嗎？", "不用等。口說用的是固定句型，不是現場組文法。先讓孩子背十個能立刻用的句子"
        "（我叫…、我喜歡…因為…、我昨天去了…），開口之後文法會自己跟上。"),
      ("發音不標準會不會影響口說？", "會影響「聽不聽得懂」，不影響「標不標準」。目標是清楚，不是像母語者。"
        "真正需要修的是會造成誤解的音，像 /l/ 和 /r/、長短母音——其他的口音是特色不是缺點。"),
      ("錄音回聽真的有用嗎？", "這是最被低估的一招。人講話時聽到的自己和別人聽到的不一樣，"
        "錄下來一放，孩子會自己發現問題，不用大人說。每週錄一次三十秒就夠。"),
      ("一天練多久？", "三到五分鐘。口說練的是反射，短而頻繁最有效。每天回答一個問題、錄一次音，"
        "比週末練半小時有用得多。"),
    ]), soft=True)
    + cta("口說是唯一一個非得有人聽你講、當場告訴你哪裡卡住的技能。" + SKILL_FAQ_TAIL)),
  faq_n=6)

PAGES["english-writing-practice"] = dict(
  target="英文寫作", index=0.81,
  h1="英文寫作怎麼練？從寫不出來到寫得完整的方法（附免費練習與範文）",
  title="英文寫作練習：短訊息到短文的方法＋免費題庫與範文解析｜埃森美語",
  desc="英文寫作練習方法：為什麼中翻英寫不好、句型模板怎麼用、短訊息與短文的結構差別，"
       "以及劍橋各級寫作免費練習——每題附範文與逐句中文解析。",
  hero="英文寫作最常見的卡點不是文法，是<strong>先在腦中想好中文再翻譯</strong>——翻出來的句子語序怪、用字硬，"
       "自己也知道不對但改不動。解法是反過來：先學會英文句子長什麼樣，再用它裝內容。",
  body=lambda: (
    sec("中翻英為什麼寫不好",
      prose("中文和英文的組織方式不同。中文可以把主詞省略、把時間放句尾、用逗號一路串下去；"
            "英文每個句子都要有主詞和動詞，時態必須標明，句子之間要有連接詞。",
            "所以逐句翻譯出來的英文，常常是<strong>文法沒錯但讀起來不像英文</strong>。",
            "換掉這個習慣的方法是<strong>句型優先</strong>：先記住幾個英文句子的骨架，寫的時候選一個骨架來裝內容，"
            "而不是先想中文再找對應的字。"))
    + sec("四個能立刻用的骨架",
      prose("<strong>表達意見：</strong>I think (that) … because …<br>"
            "<strong>比較：</strong>A is more … than B. / A is not as … as B.<br>"
            "<strong>舉例：</strong>For example, … / such as …<br>"
            "<strong>轉折：</strong>However, … / Although …, …",
            "四個骨架就能撐起一段完整的短文。先練到不用想就寫得出來，再往上加。",
            "寫完之後<strong>逐句檢查三件事</strong>：每句有沒有主詞和動詞、時態對不對、單複數對不對。"
            "這三樣佔了台灣學生作文扣分的絕大多數。"), soft=True)
    + sec("連接詞對照表：讓句子接起來的 33 個連接詞",
      prose("短文和短訊息的差別在句子之間有沒有「接頭」。這 33 個連接詞依功能分成 12 組，寫的時候照功能挑。")
      + tbl([["並列","and / also / as well","I like tea and coffee."],["對比","but / however / although","It was cold, but we went out."],
             ["原因","because / since / as","I stayed home because it rained."],["結果","so / therefore / as a result","It rained, so we stayed home."],
             ["舉例","for example / such as","I like fruit, such as apples."],["順序","first / then / after that / finally","First, mix the eggs. Then add milk."],
             ["補充","in addition / besides","In addition, the food was great."],["條件","if / unless","If it rains, we'll stay in."],
             ["目的","so that / in order to","I study hard so that I can pass."],["時間","when / while / before / after","Call me when you arrive."],
             ["讓步","even though / despite","Even though it was late, we stayed."],["總結","in short / all in all / to sum up","All in all, it was a great trip."]],
            ["功能", "連接詞", "例句"]))
    + sec("短訊息和短文：兩種不同的題型",
      prose("<strong>短訊息（25–35 字）</strong>是劍橋 KET 寫作 Part 6 的題型：讀完一個情境，回覆三件指定的事。"
            "評分看的是<strong>三件事有沒有都回到</strong>，不是文采。寫之前先把三點列出來，一點一句，寫完數一遍。",
            "<strong>短文（80 字以上）</strong>需要結構：開頭一句說立場、中間兩三句給理由和例子、結尾一句收回來。"
            "沒有結構的短文即使文法全對，分數也上不去。",
            "兩種都可以用<a href=\"/english-letter-writing-guide/\">英文書信格式</a>裡的開頭與結尾句直接套。"))
    + sec("免費寫作練習與範文",
      prose("每一題都附<strong>範文與逐句中文解析</strong>——看別人怎麼寫，比自己空想有效得多。")
      + practice_cards([
        ("/ket-rw-practice-part6/","KET 寫作 Part 6","短訊息 25–35 字・附範文","免費"),
        ("/ket-rw-practice-part7/","KET 寫作 Part 7","看圖寫故事","免費"),
        ("/pet-writing-practice-part1/","PET 寫作 Part 1","CEFR B1・電子郵件","免費"),
        ("/fce-writing-practice-part1/","FCE 寫作 Part 1","CEFR B2・議論短文","免費"),
        ("/english-letter-writing-guide/","英文書信格式","開頭、結尾與常用句","對照表"),
        ("/english-self-introduction-kids/","英文自我介紹","範例與句型","範文"),
      ]))
    + sec("英文寫作常見問題", faq([
      ("寫作要先想中文再翻譯嗎？", "盡量不要。先記住幾個英文句型骨架，寫的時候選一個來裝內容。"
        "逐句翻譯出來的英文常常文法沒錯卻不像英文，而且很難自己改回來。"),
      ("字數不夠怎麼辦？", "加理由和例子，不要加形容詞。每個論點後面接一句 because… 或 For example…，"
        "字數自然會夠，而且分數比堆砌形容詞高。"),
      ("孩子作文文法一堆錯，要全改嗎？", "不要。一次只挑一類錯誤處理——這次只看時態，下次只看單複數。"
        "整篇改到滿江紅，孩子只會學到「我不會寫」。"),
      ("KET 寫作的短訊息怎麼拿分？", "題目會指定三件要回應的事，評分看的是三件有沒有都寫到。"
        "動筆前先把三點列出來，一點寫一句，寫完數一遍。這比用字漂亮重要得多。"),
      ("要背範文嗎？", "背句型，不要背整篇。整篇背下來的範文遇到不同題目就用不上，"
        "而且閱卷者看得出來。背四到六個能套進任何題目的骨架比較實用。"),
      ("寫完自己怎麼檢查？", "三步驟：每句有沒有主詞和動詞、時態一致嗎、單複數對嗎。"
        "這三樣佔了絕大多數扣分。唸出聲來檢查特別有效，怪的地方耳朵會先發現。"),
    ]), soft=True)
    + cta("寫作最需要的是有人真的讀完並告訴你哪裡不通。" + SKILL_FAQ_TAIL)),
  faq_n=6)

# ---- /weather-english/ (2026-10-07; words in vocab_topics.json["weather"]) ----
PAGES["weather-english"] = dict(
  published="2026-10-07",
  target="天氣英文", index=1.0,
  h1="天氣英文單字 105 個對照表：怎麼說、句型、文法、溫度與發音一次學會",
  title="天氣英文單字105個對照表：怎麼說、句型、文法與發音（附 PDF）｜埃森美語",
  desc="天氣英文單字 105 個對照表，附 KK 音標與用法：晴天、下雨、颱風、寒流怎麼說，20 句常用句型、rain／rainy 的文法、溫度唸法、最常唸錯的 13 個字，附 A4 列印版 PDF。",
  hero="天氣是英文課本第一冊就出現、卻一輩子都在用的主題：跟外國人打招呼先聊天氣，寫英文日記第一行也是天氣。下面先給 105 個單字的完整對照表（附 KK 音標和用法），再講句型、文法、溫度的唸法，以及台灣學生最常唸錯的字。",
  body=lambda: (
    sec("天氣英文單字表（105 個，附唸法與用法）",
      prose("按情境分成六組：天氣狀況、溫度與體感、季節、台灣天氣、預報用語、天氣用品。第三欄是<strong>唸法和用法</strong>——KK 音標之外，也標出從中文直譯最容易錯的地方（大雨是 heavy rain，不是 big rain；地震不是天氣）。",
        "季節常和月份一起出現，月份的說法與縮寫在 <a href=\"/months-english/\">月份英文對照表</a>，星期在 <a href=\"/days-of-week-english/\">星期英文</a>；更多主題單字在 <a href=\"/english-vocabulary-by-topic/\">主題單字總表</a>。")
      + grouped([(g[0], [list(r) for r in g[1]]) for g in DATA["weather"]], ["英文", "中文", "唸法／用法"]))
    + sec("天氣英文怎麼說：20 個常用句型",
      prose("問天氣只有兩種問法要記：<strong>How's the weather?</strong>（天氣怎麼樣？）和 <strong>What's the weather like?</strong>（天氣像什麼樣子？）——第二句的 like 是「像」，不是「喜歡」，不能省掉。回答一律是 <strong>It's + 形容詞</strong>：It's sunny.、It's cold.。",
        "這也是<a href=\"/english-diary-guide/\">英文日記</a>第一行的寫法：Friday, August 7 · Sunny——日期後面接一個天氣形容詞就好。")
      + tbl([
        ["How's the weather?", "天氣怎麼樣？", "最口語的問法，問今天或某個地方"],
        ["What's the weather like today?", "今天天氣如何？", "課本的標準問句；like 不能省"],
        ["What's the weather like in Taipei in May?", "五月的台北天氣怎麼樣？", "問某地、某個時候的典型天氣"],
        ["What's the forecast for tomorrow?", "明天的預報怎麼說？", "問預報"],
        ["Is it going to rain?", "會下雨嗎？", "出門前問一句"],
        ["What's the temperature?", "現在幾度？", "問溫度；回答 It's 28 degrees."],
        ["It's sunny.", "出太陽。", "It's + 形容詞，最基本的句型"],
        ["It's cloudy and cool.", "多雲又涼。", "兩個形容詞用 and 連接"],
        ["It's raining.", "正在下雨。", "此刻正在下：be + V-ing"],
        ["It's pouring.", "雨下得超大。", "口語的「傾盆大雨」"],
        ["It looks like rain.", "看起來要下雨了。", "看天色判斷；這裡的 rain 是名詞"],
        ["It's going to rain this afternoon.", "下午會下雨。", "預測未來"],
        ["There's a typhoon coming.", "有颱風要來了。", "颱風季必用"],
        ["The high will be 32 degrees.", "最高溫會到 32 度。", "預報句型；最低溫說 The low will be…"],
        ["It's hot and humid.", "又熱又濕。", "台灣夏天的標準答案"],
        ["It's getting cold.", "天氣變冷了。", "get + 形容詞 = 變得……"],
        ["What a nice day!", "天氣真好！", "感嘆句；也可以說 It's a beautiful day."],
        ["The weather is terrible.", "天氣糟透了。", "weather 不可數，前面不加 a"],
        ["Take an umbrella. It might rain.", "帶把傘，可能會下雨。", "提醒別人"],
        ["Is school cancelled tomorrow because of the typhoon?", "明天因為颱風停課嗎？", "問颱風假最自然的說法"],
      ], ["英文", "中文", "什麼時候用"]), soft=True)
    + sec("天氣英文文法：名詞、形容詞、動詞怎麼分",
      prose("天氣單字最常錯的不是拼字，是<strong>詞性</strong>。rain 是名詞也是動詞，rainy 是形容詞；sun 是名詞，sunny 才是形容詞——「今天出太陽」是 It's sunny.，不是 It's sun.。下表把常用的天氣字三種詞性排在一起：")
      + tbl([
        ["rain", "rainy", "to rain", "雨／下雨的／下雨"],
        ["sun", "sunny", "—", "太陽／晴朗的"],
        ["wind", "windy", "—", "風／風大的"],
        ["snow", "snowy", "to snow", "雪／下雪的／下雪"],
        ["cloud", "cloudy", "—", "雲／多雲的"],
        ["fog", "foggy", "—", "霧／有霧的"],
        ["storm", "stormy", "—", "暴風雨／暴風雨的"],
        ["mist", "misty", "—", "薄霧／有薄霧的"],
        ["haze", "hazy", "—", "霾／有霾的"],
        ["frost", "frosty", "—", "霜／結霜的、冷冽的"],
        ["ice", "icy", "—", "冰／結冰的、冰冷的"],
        ["breeze", "breezy", "—", "微風／有微風的"],
        ["thunder", "—", "to thunder", "雷／打雷"],
        ["drizzle", "—", "to drizzle", "毛毛雨／下毛毛雨"],
        ["humidity", "humid", "—", "濕度／潮濕的"],
        ["heat", "hot", "to heat up", "高溫／熱的／變熱"],
      ], ["名詞", "形容詞", "動詞", "中文"])
      + prose("<strong>It's raining 和 It's rainy 差在哪？</strong> It's raining 是現在進行式——<em>此刻</em>正在下；It's rainy 是形容詞——描述整體狀態，「今天是雨天」。看著窗外在下雨說 It's raining.；形容基隆的冬天說 It's rainy.。習慣性的下雨用簡單現在式：It rains a lot in Keelung.（基隆很常下雨。）",
        "<strong>天氣句一律用 It 開頭。</strong>天氣沒有真正的主詞，英文用 it 補位（虛主詞）：It's hot.、It's windy.、It's going to rain.。台灣學生常寫 Today is rain. 或 The weather is rain.——rain 不是形容詞，正確是 It's raining today. 或 It's rainy today.。",
        "<strong>rain、snow、weather 都是不可數名詞。</strong>「很多雨」是 a lot of rain，不是 many rains；「一場雨」不說 a rain；「天氣很好」是 nice weather，前面不加 a。<strong>大小不能直譯</strong>：大雨是 heavy rain、大風是 strong wind、大太陽是 bright sun（或直接說 It's really sunny.）——big 只用在尺寸。",
        "季節和月份前面的介系詞用 in（in summer、in July），日期用 on——完整規則見 <a href=\"/in-on-at-prepositions/\">in／on／at 用法</a>。"))
    + sec("溫度怎麼說：28 度、零下、華氏",
      prose("<strong>28 度 = twenty-eight degrees</strong>。口語通常不加 Celsius（攝氏），要講清楚單位時說 twenty-eight degrees Celsius；一度是單數 one degree，其餘都加 s。常用句：It's 28 degrees.（現在 28 度。）、The high will be 32.（最高溫 32 度。）、It's in the 30s.（三十幾度。）",
        "<strong>零下</strong>有三種說法：minus five（負五度）、five below zero（零下五度）、口語直接說 five below。<strong>美國用華氏（Fahrenheit）</strong>，台灣用攝氏：換算公式是 °F = °C × 9 ÷ 5 + 32，°C = (°F − 32) × 5 ÷ 9。心算法：攝氏乘以 2 再加 30，就是華氏的大概值。")
      + tbl([
        ["−5°C", "minus five degrees／five below zero", "23°F"],
        ["0°C", "zero degrees", "32°F"],
        ["10°C", "ten degrees", "50°F"],
        ["15°C", "fifteen degrees", "59°F"],
        ["20°C", "twenty degrees", "68°F"],
        ["25°C", "twenty-five degrees", "77°F"],
        ["28°C", "twenty-eight degrees", "82.4°F"],
        ["30°C", "thirty degrees", "86°F"],
        ["32°C", "thirty-two degrees", "89.6°F"],
        ["35°C", "thirty-five degrees", "95°F"],
        ["37°C", "thirty-seven degrees（人的體溫）", "98.6°F"],
        ["38°C", "thirty-eight degrees", "100.4°F"],
      ], ["攝氏", "英文怎麼說", "華氏（美國）"])
      + prose("數字本身唸不順的話，先看 <a href=\"/english-numbers-guide/\">英文數字 1-100 對照表</a>。"), soft=True)
    + sec("天氣英文發音：台灣學生最常唸錯的 13 個字",
      prose("天氣單字有幾個固定的發音陷阱：th 的舌位、ou 和 oo 的母音、重音的位置。下表每個字都標 KK 音標，並用中文說明哪裡容易錯；KK 符號看不懂的話，先看 <a href=\"/kk-phonetic-chart/\">KK 音標表</a>。")
      + tbl([
        ["weather", "天氣", "/ˈwɛðɚ/　和 whether（是否）完全同音；th 有聲，舌尖輕咬"],
        ["whether", "是否", "/ˈwɛðɚ/　I don't know whether it will rain.（我不知道會不會下雨。）"],
        ["cloudy", "多雲的", "/ˈklaʊdɪ/　ou 唸「凹」/aʊ/，不是「ㄡ」"],
        ["thunder", "雷", "/ˈθʌndɚ/　th 無聲 /θ/，舌尖伸出，不是 s 也不是 t"],
        ["humid", "潮濕的", "/ˈhjumɪd/　開頭是 h + /ju/，唸 hyoo-mid，h 不能掉"],
        ["typhoon", "颱風", "/taɪˈfun/　重音在後：tai-FOON，第一個音節要輕"],
        ["temperature", "溫度", "/ˈtɛmprətʃɚ/　美式唸三個音節 TEM-pra-cher，重音在第一"],
        ["drought", "乾旱", "/draʊt/　ough 唸 /aʊ/，和 out 押韻；結尾是 t"],
        ["flood", "洪水", "/flʌd/　oo 唸 /ʌ/（和 blood 一樣），不是 food 的 /u/"],
        ["autumn", "秋天", "/ˈɔtəm/　字尾的 n 不發音"],
        ["Celsius", "攝氏", "/ˈsɛlsɪəs/　SEL-see-us，三個音節，重音在第一"],
        ["lightning", "閃電", "/ˈlaɪtnɪŋ/　兩個音節 LITE-ning；lightening（變亮）是另一個字"],
        ["climate", "氣候", "/ˈklaɪmɪt/　KLY-mit，第二音節弱化，不唸 mate"],
      ], ["英文", "中文", "KK 音標與提示"])
      + prose("最值得記的一組是 <strong>weather 和 whether</strong>：兩個字<strong>完全同音</strong>（/ˈwɛðɚ/），聽力裡只能靠句意分辨——I don't know whether it will rain.（我不知道會不會下雨。）裡的是「是否」，不是天氣。"))
    + sec("天氣英文練習與學習單",
      prose("先不看表，把下面十題填完再對答案。每格填一個字（第 7 題填兩個字）。",
        "1. It's ______ today. Bring your sunglasses.（今天出太陽，帶太陽眼鏡。）",
        "2. Look at the dark clouds. It looks like ______.（看那些烏雲，看起來要下雨了。）",
        "3. It's 35 degrees. It's so ______!（35 度，好熱！）",
        "4. I can't see the road. It's too ______.（看不到路，霧太濃了。）",
        "5. There's a ______ coming this weekend. School might be closed.（週末有颱風要來，可能會停課。）",
        "6. ______ the weather like in Taipei in May?（五月的台北天氣怎麼樣？）",
        "7. It ______ ______ right now. Take an umbrella.（現在正在下雨，帶把傘。）",
        "8. The ______ will be 32 degrees tomorrow.（明天最高溫 32 度。）",
        "9. Minus three degrees? That's three ______ zero!（零下三度？那是零度以下三度！）",
        "10. I don't know ______ it will rain tomorrow.（我不知道明天會不會下雨。）",
        "<strong>答案：</strong>1. sunny　2. rain　3. hot　4. foggy　5. typhoon　6. What's　7. is raining　8. high　9. below　10. whether",
        "想印出來當學習單：本頁最上面那張 105 個單字的對照表有免費的 A4 列印版 PDF（在第一張表上方的下載區），貼在書桌前，或讓孩子遮住中文那一欄自我測驗。"), soft=True)
    + sec("天氣英文常見問題", faq([
      ("「天氣」的英文怎麼說、怎麼唸？", "weather，KK 音標 /ˈwɛðɚ/，和 whether（是否）同音。注意 weather 是「天氣」——今天、明天的狀況；climate 才是「氣候」——一個地方長期的平均狀態：Taiwan has a humid climate.（台灣的氣候潮濕。）"),
      ("「今天天氣如何」英文怎麼說？", "How's the weather today? 或 What's the weather like today? 兩句都對；第二句的 like 不能省。回答用 It's + 形容詞：It's sunny and hot.（出太陽又熱。）"),
      ("下雨是 rain、rainy 還是 raining？", "三個都對，看詞性。rain 是名詞（heavy rain）或動詞（It rains a lot.）；raining 是正在下（It's raining.）；rainy 是形容詞（a rainy day、It's rainy today.）。最常見的錯誤是 Today is rain.——rain 不能直接當形容詞用。"),
      ("颱風的英文是 typhoon 還是 hurricane？", "同一種熱帶風暴，依發生的海域叫不同名字：西北太平洋（台灣、日本、菲律賓）叫 typhoon，大西洋和東北太平洋（美國）叫 hurricane，印度洋和南太平洋叫 cyclone。颱風假沒有對應的英文單字，台灣人說 typhoon day off，對外國人最清楚的說法是 School and work are cancelled because of the typhoon.（因為颱風停班停課。）"),
      ("「悶熱」和「濕冷」英文怎麼說？", "悶熱是 muggy 或 humid：It's so muggy today.（今天好悶。）熱得黏黏的口語說 sticky。濕冷不用 humid，用 damp：It's cold and damp.（又冷又濕。）台北冬天那種冷，美國人會說 a damp cold（濕冷）。"),
      ("孩子怎麼學天氣英文最有效？", "不用背表。每天早餐問一句 How's the weather?，孩子看窗外回答 It's cloudy.，一週就記住七、八個字；再把天氣寫進英文日記的第一行，單字每天都在用。表留著查就好。"),
    ]), soft=False)
    + cta("天氣是每天都能練的話題——早餐問一句 How's the weather?，孩子答得出來，單字才算真的學會。我們的課堂每天都從天氣開場，孩子開口的次數比背表多得多。")),
  faq_n=6)

# ---- /time-english/ (2026-10-07; words in vocab_topics.json["time"]) ----
DATA_TIME = DATA["time"]
PAGES["time-english"] = dict(
  published="2026-10-07",
  target="時間英文", index=1.0,
  h1="12pm 是中午 12 點：時間英文 am／pm 怎麼分、幾點幾分說法與縮寫表",   # 11-12: Google showed the H1, not the title; lead with the answer like the #1 page
  title="時間英文怎麼說？幾點幾分說法 43 句、am／pm 寫法與縮寫對照表｜埃森美語",
  desc="時間英文對照表：幾點幾分 43 種說法、a.m.／p.m. 寫法與 12 p.m. 的意思、19 個縮寫、83 個時間單字、at／in／on 用法與問答句型——美籍持證教師整理，附 A4 PDF。",
  hero="時間英文最常被問的不是單字，而是「7:05 怎麼唸」「12 p.m. 是中午還是半夜」「at 還是 in」。下面先給 43 種幾點幾分的說法對照表，再把 a.m.／p.m. 寫法、縮寫、83 個時間單字、介系詞和問答句型一次講清楚。",
  body=lambda: (
    sec("幾點幾分英文怎麼說",
      prose("唸時間有兩套系統，<strong>兩套都對</strong>：一套是<strong>直接唸數字</strong>（7:45 → seven forty-five），任何時間都能用，美式最常見；另一套是 <strong>past／to</strong>（a quarter to eight），英式較常用，但聽力考試和母語者口語都會出現，所以兩套都要認得。",
        "下表第二欄是數字時間與中文，第三欄是唸法與用法提醒。整點、幾分、一刻與半、差幾分、上午下午各一組。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA_TIME["clock"]], ["英文", "中文", "唸法／用法"]))
    + sec("時間英文寫法與縮寫：a.m.、p.m. 與 12／24 小時制",
      prose("<strong>a.m. 是拉丁文 ante meridiem（中午之前），p.m. 是 post meridiem（中午之後）</strong>。a.m. 管午夜 12:00 到上午 11:59，p.m. 管中午 12:00 到晚上 11:59。所以 <strong>12 p.m. 是中午、12 a.m. 是午夜</strong>——這是最多人搞反的一點，連母語者也常弄錯，寫作時最保險的做法是直接寫 noon 和 midnight。",
        "<strong>寫法</strong>：美式新聞與教科書多寫小寫加句點的 <strong>a.m.／p.m.</strong>，數字和縮寫之間空一格（7 a.m.、9:30 p.m.）；大寫 AM／PM、不加句點的 am／pm 也都看得到、都被接受，<strong>同一份文件裡保持一致</strong>就好。a.m.／p.m. 本身已經說明了上午下午，所以不要再疊上 in the morning（7 a.m. in the morning 是贅字），也不和 o'clock 連用（要說 7 p.m. 或 seven in the evening，不說 7 o'clock p.m.）。",
        "<strong>12 小時制與 24 小時制</strong>：台灣的課表、車票習慣寫 19:00，但英語國家口語幾乎只用 12 小時制——19:00 要說 seven p.m. 或 seven in the evening，不會說 nineteen o'clock。24 小時制在英文裡主要出現在軍隊、航空與英國的交通時刻表，唸法是 nineteen hundred（19:00）、fourteen thirty（14:30）。",
        "<strong>冒號與 o'clock</strong>：時和分之間美式用冒號（7:05），英式有時用句點（7.05）。o'clock 來自 of the clock，<strong>只用在整點</strong>：seven o'clock 對，seven thirty o'clock 錯。<strong>7 點 5 分</strong>這種分鐘數小於 10 的時間，0 要唸成 oh：seven oh five；不唸 seven five，也不唸 seven zero five。",
        "下表是時間相關的常用縮寫；e.g.、i.e.、etc. 這些一般縮寫在 <a href=\"/english-abbreviations-guide/\">英文縮寫大全</a>。")
      + tbl([[a, b, c] for a, b, c in DATA_TIME["abbr"]], ["縮寫", "全文", "中文／用法"]), soft=True)
    + sec("時間英文單字表（83 個）",
      prose("幾點幾分會說了，接下來是讓句子完整的字：時間單位、一天的時段、頻率、前後早晚，以及時鐘本身的部件。第三欄是常用搭配或例句，<strong>背的時候連搭配一起背</strong>，單字才用得出來。數字的唸法在 <a href=\"/english-numbers-guide/\">英文數字 1-100</a>，星期和月份在 <a href=\"/days-of-week-english/\">星期英文</a>與 <a href=\"/months-english/\">月份英文</a>。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA_TIME["words"]], ["英文", "中文", "用法／例子"]))
    + sec("時間的介系詞：at、in、on 怎麼選",
      prose("時間介系詞的規則只有一條：<strong>時刻用 at、時段用 in、日子用 on</strong>。at seven、at noon；in the morning、in May、in 2026；on Monday、on May 5。唯一要硬記的例外是 <strong>at night</strong>——night 雖然是時段，卻用 at。",
        "另外三個常混的字：<strong>in ten minutes</strong> 是「十分鐘後」，不是「在十分鐘內」；<strong>by five</strong> 是「最晚五點」（截止），<strong>until five</strong> 是「一直到五點」（持續）。完整規則與練習題在 <a href=\"/in-on-at-prepositions/\">in on at 用法全攻略</a>，日期的寫法與唸法在 <a href=\"/english-dates-guide/\">英文日期怎麼寫</a>，5 日、13 日這種序數在 <a href=\"/ordinal-numbers-english/\">英文序數</a>。")
      + tbl([[a, b, c] for a, b, c in DATA_TIME["preps"]], ["英文", "中文", "規則"]), soft=True)
    + sec("問時間、回答時間的句型與用法",
      prose("問時間最常用的就是 <strong>What time is it?</strong>，客氣一點說 <strong>Do you have the time?</strong>（一定要有 the，少了 the 變成「你有空嗎」）。回答一律用 <strong>It's…</strong> 開頭。問某件事幾點開始，用 <strong>What time does… start?</strong>，回答 <strong>It starts at…</strong>。",
        "<strong>時間英文用法</strong>最常錯的是「花時間」：事情花時間用 <strong>take</strong>（It takes twenty minutes.），人花時間用 <strong>spend</strong>（I spend an hour on homework.），持續多久用 <strong>last</strong>（The movie lasts two hours.）。問「多久」是 <strong>How long</strong>，不是 How long time；問「幾次」是 <strong>How many times</strong>；問「多常」是 <strong>How often</strong>。")
      + grouped([(g[0], [[a, b, c] for a, b, c in g[1]]) for g in DATA_TIME["sentences"]], ["英文", "中文", "用法"]))
    + sec("台灣學生最常錯的 5 個時間說法",
      prose("這五個錯誤幾乎每個班都會出現，多半是把中文語序直接搬到英文裡。看一次就記得住。")
      + tbl([[a, b, c] for a, b, c in DATA_TIME["mistakes"]], ["常見錯誤", "正確說法", "為什麼"]), soft=True)
    + sec("時間英文常見問題", faq([
      ("「現在幾點」英文怎麼說？", "What time is it? 最常用；對陌生人或長輩可以說 Do you have the time? 或 Could you tell me the time?（Do you have the time 一定要有 the，少了 the 是在問「你有空嗎」）。回答用 It's 開頭：It's seven thirty."),
      ("a.m. 和 p.m. 是什麼意思？怎麼寫？", "來自拉丁文：a.m.＝ante meridiem（中午之前），p.m.＝post meridiem（中午之後）。美式寫法是小寫加句點、前面空一格：7 a.m.、9:30 p.m.；AM／PM、am／pm 也都被接受，同一篇文章保持一致就好。"),
      ("12 p.m. 是中午還是半夜？", "12 p.m. 是中午，12 a.m. 是午夜。p.m. 是「中午之後」，中午 12:00 正好是下午的起點，所以歸 p.m.；午夜是一天的開始，歸 a.m.。因為太多人搞混，正式文件和母語者都建議直接寫 noon（中午）和 midnight（午夜）。"),
      ("7:05 英文怎麼唸？", "seven oh five——分鐘數小於 10 時，0 要唸成 oh。也可以說 five past seven（英式）或 five after seven（美式）。七點整才是 seven o'clock，後面有分鐘就不加 o'clock。"),
      ("時間前面用 at 還是 in？", "時刻用 at（at seven、at seven thirty、at noon），時段用 in（in the morning、in the afternoon），星期和日期用 on（on Monday、on May 5）。唯一的例外是 at night。"),
      ("英文會用 24 小時制嗎？19:00 怎麼說？", "口語幾乎不用。英語國家日常都說 12 小時制，19:00 要說 seven p.m. 或 seven in the evening。24 小時制只出現在軍隊、航空和英國的交通時刻表，唸成 nineteen hundred，不是 nineteen o'clock。"),
    ]), soft=True)
    + cta("幾點幾分、多久、多常——這些句子考的是「開口不用想」。我們的小班課每天用英文約時間、排行程，孩子從想半天到脫口而出，差的只是練習次數。")),
  faq_n=6)

# ---- /food-english/ (2026-10-07; words in vocab_topics.json["food"]) ----

PAGES["food-english"] = dict(
  published="2026-10-07",
  target="食物英文", index=1.0,
  h1="食物英文對照表：335 個單字，台灣小吃 58 道、早餐英文與介紹一道菜的說法",
  title="食物英文單字大全 335 個：台灣小吃、早餐英文對照表（附 PDF）｜埃森美語",
  desc="食物英文對照表：台灣小吃 58 道（珍珠奶茶、滷肉飯、蛋餅）與分類單字 220 個；"
       "附 breakfast 唸法、早餐店點餐會話、用英文介紹一道菜——美籍持證教師整理，附 A4 PDF。",
  hero="市面上的食物英文表多半是從國外教材翻過來的，所以查得到 bacon（培根）、cereal（麥片），"
       "卻查不到滷肉飯、蚵仔煎和蛋餅——偏偏那才是台灣孩子天天在吃、最想跟外國朋友介紹的。"
       "這份表把台灣小吃放在第一組，接著是分類單字、早餐店點餐會話，和用英文介紹一道菜的六句模板。",
  body=lambda: (
    sec("台灣常見食物英文對照表（58 道）",
      prose("第三欄是<strong>唸法與用法</strong>：哪些字外國人其實不這樣叫（珍珠奶茶在美國多說 boba）、"
            "哪些可以直接用拼音（xiaolongbao、gua bao）、以及台灣學生最容易唸錯的音。"
            "這一組的說法在英語系國家也通用，點餐或跟外師介紹時直接說就懂。")
      + tbl(DATA["food"][0][1], ["英文", "中文", "唸法／用法"]))
    + sec("食物英文單字大全（分類 220 個）",
      prose("按情境分九組，從早餐桌一路到餐廳點餐。第三欄標了<strong>可數／不可數</strong>與容易唸錯的音——"
            "這兩件事正是食物英文最常被扣分的地方。",
            "水果只放 10 個最常用的，完整 101 種（含芭樂、蓮霧、釋迦）請看"
            "<a href=\"/fruits-english-vocabulary/\">水果英文對照表</a>；"
            "動物與身體部位另有<a href=\"/animals-english-vocabulary/\">動物英文</a>與"
            "<a href=\"/body-parts-english/\">身體部位英文</a>，其他主題都整理在"
            "<a href=\"/english-vocabulary-by-topic/\">英文單字主題總覽</a>。")
      + grouped(DATA["food"][1:10], ["英文", "中文", "唸法／用法"]), soft=True)
    + sec("早餐英文怎麼說、怎麼唸：breakfast 的發音與早餐店點餐會話",
      prose("早餐的英文是 <strong>breakfast</strong>，唸 <strong>/ˈbrɛkfəst/</strong>——重音在前，像 <em>brek</em>-fist，"
            "第二個音節很輕，<strong>不是「break-fast」</strong>（布瑞克—發斯特）。"
            "它原本的意思是「打破（break）一夜的禁食（fast）」，但兩個字黏在一起之後，母音都縮短了。"
            "拼字最常見的錯是漏掉 k 或 a：breakfast 一共 9 個字母。",
            "<strong>早午餐是 brunch</strong>（breakfast ＋ lunch），唸 /brʌntʃ/。"
            "吃早餐說 <strong>have breakfast</strong>（eat breakfast 也可以），前面<strong>不加 a</strong>："
            "I have breakfast at seven.（我七點吃早餐。）只有加了形容詞才會出現 a：a big breakfast（豐盛的早餐）。"
            "沒吃早餐是 skip breakfast。",
            "<strong>What do you want for breakfast?</strong>（早餐想吃什麼？）<br>"
            "<strong>What did you have for breakfast?</strong>（你早餐吃了什麼？）<br>"
            "<strong>I had an egg pancake and soy milk.</strong>（我吃了蛋餅和豆漿。）<br>"
            "<strong>Breakfast is ready!</strong>（早餐好了！）<br>"
            "<strong>Did you eat breakfast?</strong>（你吃早餐了嗎？）")
      + "<h3>早餐店點餐會話（10 句）</h3>"
      + prose("台灣早餐店的點法——外師來台灣最常問的就是這一段。<strong>店員</strong>是 clerk，<strong>客人</strong>是 customer：",
            "<strong>Clerk:</strong> Good morning! What can I get for you?<br>（店員：早安！要點什麼？）<br>"
            "<strong>Customer:</strong> Hi, I'd like an egg pancake and a soy milk, please.<br>（客人：你好，我要一份蛋餅和一杯豆漿。）<br>"
            "<strong>Clerk:</strong> Would you like the soy milk hot or iced?<br>（店員：豆漿要熱的還是冰的？）<br>"
            "<strong>Customer:</strong> Iced, please. Can I get it with less sugar?<br>（客人：冰的，謝謝。可以少糖嗎？）<br>"
            "<strong>Clerk:</strong> Sure. Anything else?<br>（店員：好的。還要別的嗎？）<br>"
            "<strong>Customer:</strong> Can I add cheese to the egg pancake?<br>（客人：蛋餅可以加起司嗎？）<br>"
            "<strong>Clerk:</strong> Of course. For here or to go?<br>（店員：當然可以。內用還是外帶？）<br>"
            "<strong>Customer:</strong> To go, please. How much is that?<br>（客人：外帶，謝謝。總共多少錢？）<br>"
            "<strong>Clerk:</strong> That'll be sixty-five dollars.<br>（店員：總共 65 元。）<br>"
            "<strong>Customer:</strong> Here you go. Thank you!<br>（客人：給你。謝謝！）",
            "三個最實用的句型：<strong>I'd like …</strong>（我要…）比 I want 有禮貌；"
            "<strong>Can I get it with …／without …?</strong>（可以加…／不加…嗎？）；"
            "<strong>For here or to go?</strong>（內用還是外帶？）——回答只要說 For here 或 To go 就好。"
            "道謝與回應的更多說法在<a href=\"/thank-you-english/\">謝謝英文</a>。")
      + "<h3>菜單上真的看得到的縮寫</h3>"
      + prose("台灣早餐店的菜單幾乎都是中文，但國外的早餐店、速食店菜單真的會出現這幾個縮寫，看懂就不會點錯：")
      + tbl(DATA["food"][13][1], ["縮寫", "全稱", "中文"]))
    + sec("食物英文介紹：怎麼用英文介紹一道菜",
      prose("介紹一道菜不需要高級單字，需要的是<strong>固定順序</strong>：叫什麼、是什麼做的、什麼味道、哪裡吃得到、怎麼吃、你的推薦。"
            "下面六句照著套，換掉斜體的部分就能介紹任何一道菜：",
            "1. <strong>It's called</strong> <em>lu rou fan</em>, or <em>braised pork rice</em>.（它叫滷肉飯，英文是 braised pork rice。）<br>"
            "2. <strong>It's made of</strong> <em>rice, minced pork, and soy sauce</em>.（它是用飯、豬絞肉和醬油做的。）<br>"
            "3. <strong>It tastes</strong> <em>savory and a little sweet</em>.（吃起來鹹香，帶一點甜。）<br>"
            "4. <strong>You can find it at</strong> <em>night markets and small restaurants all over Taiwan</em>.（在台灣的夜市和小吃店都吃得到。）<br>"
            "5. <strong>People usually eat it with</strong> <em>a tea egg or pickled vegetables</em>.（大家通常配茶葉蛋或醬菜一起吃。）<br>"
            "6. <strong>My favorite is</strong> <em>the one near my school</em>—you should try it!（我最喜歡學校附近那家——你一定要試試！）",
            "套到珍珠奶茶上：It's called bubble tea. It's made of black tea, milk, and tapioca pearls. "
            "It tastes sweet and milky, and the pearls are chewy.（它叫珍珠奶茶。用紅茶、牛奶和粉圓做的。喝起來甜甜的、有奶味，珍珠很 Q。）",
            "沒有英文名字的菜，母語者的做法是<strong>描述它</strong>：<strong>It's a kind of</strong> savory pancake.（它是一種鹹的煎餅。）／"
            "<strong>It's a bit like</strong> a dumpling, but bigger.（有點像水餃，但比較大。）這兩句比硬記一個沒人用的譯名實用得多。")
      + "<h3>味道與口感單字表（25 個）</h3>"
      + prose("第三句 It tastes… 最需要這些字。每個都附一句可以直接用的例句——台灣人說的「Q」，英文最接近的就是 chewy。")
      + tbl(DATA["food"][10][1], ["英文", "中文", "例句"]), soft=True)
    + sec("可數還是不可數？食物英文的文法",
      prose("食物英文最常被扣分的不是單字，是<strong>可數與不可數</strong>。規則：<strong>一個一個算得出來的可數</strong>"
            "（an apple、two eggs、three dumplings）；<strong>一團、一堆、算不出「一個」的不可數</strong>"
            "（rice、bread、water、meat、cheese、soup）。不可數名詞<strong>沒有複數、前面不加 a</strong>："
            "✅ some rice　❌ <s>a rice</s>　❌ <s>two breads</s>。",
            "要說「一碗、一片、一杯」，就把<strong>容器或單位</strong>放前面——這才是數不可數名詞的方法：")
      + tbl(DATA["food"][11][1], ["英文", "中文", "唸法／用法"])
      + prose("<strong>同一個字兩種身分</strong>：chicken 當動物可數（a chicken 一隻雞）、當肉不可數（some chicken 一些雞肉）；"
            "cake 整個可數（a cake）、切下來一塊不可數（a piece of cake）；"
            "coffee 不可數，但點餐時說 two coffees（兩杯咖啡）是通用的口語。",
            "<strong>food 什麼時候加 s？</strong>food 通常不可數：I like Taiwanese food.（我喜歡台灣菜。）"
            "只有在講「各種不同種類的食物」時才用 foods：Taiwan has many kinds of street foods.（台灣有很多種街頭小吃。）"
            "寫作文時，不確定就用 food。"))
    + sec("食物英文 A–Z 索引（26 個）",
      prose("一個字母一個食物，拿來做字母書、單字卡或教室海報剛好。X 真的很難——xiaolongbao（小籠包）是國外菜單上真的看得到的字，"
            "台灣孩子用自己的食物補上這一格再合理不過。字母本身的寫法與練習在"
            "<a href=\"/english-alphabet-guide/\">英文字母教學</a>，顏色單字在"
            "<a href=\"/colors-english-vocabulary/\">顏色英文對照表</a>。")
      + tbl(DATA["food"][12][1], ["字母", "英文", "中文"]), soft=True)
    + sec("食物英文繪本：6 本用「吃」學單字的經典",
      prose("食物是繪本最常見的主題之一——因為孩子對「吃」有感覺，單字不用背就記得。"
            "下面六本在台灣的書店和圖書館都找得到，這裡只列書名與作者；怎麼依年齡挑、怎麼唸給孩子聽，請看"
            "<a href=\"/english-picture-books-guide/\">英文繪本怎麼選</a>。")
      + tbl(DATA["food"][14][1], ["書名", "作者", "一句話介紹"]))
    + sec("食物英文常見問題", faq([
      ("食物的英文是 food 還是 foods？", "大多數時候用 food，它是不可數名詞：I like Taiwanese food（我喜歡台灣菜）、"
        "Do you like spicy food?（你喜歡吃辣嗎？）。只有在強調「各種不同種類」時才用 foods，例如 street foods（各種街頭小吃）。"
        "不確定就用 food，不會錯。"),
      ("早餐的英文 breakfast 怎麼唸？", "/ˈbrɛkfəst/，重音在第一個音節，唸起來像 brek-fist，第二個音節很輕。"
        "不要唸成 break（布瑞克）加 fast（發斯特）——兩個字黏在一起之後母音都縮短了。早午餐是 brunch /brʌntʃ/。"),
      ("珍珠奶茶的英文是 bubble tea 還是 boba？", "兩個都對，看地區。美國（尤其西岸）多說 boba，英國和澳洲多說 bubble tea，"
        "pearl milk tea 也聽得懂。珍珠本身是 tapioca pearls，口語也直接叫 boba 或 pearls。"
        "少糖是 less sugar，半糖是 half sugar，去冰是 no ice。"),
      ("滷肉飯的英文怎麼說？", "最通行的是 braised pork rice，也有人寫 minced pork rice（強調是絞肉），或直接用拼音 lu rou fan。"
        "braised 是「用醬汁慢燉、滷」的意思，唸 /brezd/。向外國朋友介紹可以說："
        "It's rice with braised minced pork on top.（飯上面放滷過的豬絞肉。）"),
      ("蛋餅、豆漿、飯糰的英文是什麼？", "蛋餅是 egg pancake，也說 Taiwanese egg crepe，很多外國人直接說 dan bing；"
        "豆漿是 soy milk（鹹豆漿 savory soy milk）；飯糰是 rice ball，台式的常直接說 fan tuan，和日式的 onigiri 不同。"
        "早餐店點餐可以說：I'd like an egg pancake and an iced soy milk, to go.（我要一份蛋餅和一杯冰豆漿，外帶。）"),
      ("怎麼讓孩子記住食物英文？", "在餐桌上用，不要在書桌上背。每餐挑一樣食物問一句 What's this?（這是什麼？）、"
        "吃完問 How does it taste?（吃起來怎麼樣？），一週下來自然記住二十個字。"
        "進階一點，讓孩子用本頁的六句模板向家人「介紹」今天的晚餐——講得出來，才算真的會。"),
    ]), soft=True)
    + cta("食物英文最好的教室是餐桌和夜市。我們的小班課用點餐、介紹家鄉菜這些真實情境練，"
          "孩子講出來的不是背過的單字表，是能帶外國朋友去吃一碗牛肉麵的句子。")),
  faq_n=6)

# ---- /sports-english/ (2026-10-16, 3k plan D9; words in vocab_topics.json["sports"]) ----
# Zero GSC rows for 運動 anywhere on the site before this page, so it competes with nothing of ours.
# Not the on-hold PE subject page: this is the vocabulary lookup class (table first, PDF, rules).
PAGES["sports-english"] = dict(
  published="2026-10-16",
  target="運動英文", index=0.6,   # pool unmeasured; the plan's topic-page median is 1.2 views/day
  h1="運動英文單字 120 個對照表：球類、田徑、play／do／go 用法與運動會說法",
  title="運動英文單字 120 個：球類、play/do/go 用法與運動會（附 PDF）｜埃森美語",
  desc="運動英文單字 120 個對照表，附唸法與用法：籃球、羽毛球、跆拳道、大隊接力怎麼說，play／do／go 怎麼選，15 句聊運動的句型、美式與英式差異，附 A4 列印版 PDF。",
  hero="運動是孩子最愛聊、也最常在英文課本出現的主題：自我介紹要說 I like playing basketball，運動會要喊 Go, go, go!。下面先給 120 個運動單字的完整對照表（附唸法和用法），再講 play、do、go 怎麼選、聊運動的句型、美式和英式的差別，最後有十題練習。",
  body=lambda: (
    sec("運動英文單字表（120 個，附唸法與用法）",
      prose("按類別分成七組：球類、田徑與個人運動、水上與冬季運動、武術、器材與場地、比賽與人物、運動會。第三欄是<strong>唸法和用法</strong>——容易唸錯的字標了 KK 音標，也標出中文直譯最容易錯的地方（足球在美國是 soccer、平手是 tie、羽毛球的球本身另有名字）。",
        "比數、名次要用到數字和序數，見 <a href=\"/english-numbers-guide/\">英文數字 1-100 對照表</a> 和 <a href=\"/ordinal-numbers-english/\">序數英文</a>；更多主題單字在 <a href=\"/english-vocabulary-by-topic/\">主題單字總表</a>。")
      + grouped([(g[0], [list(r) for r in g[1]]) for g in DATA["sports"]], ["英文", "中文", "唸法／用法"]))
    + sec("play、do、go 怎麼選：運動動詞的規則",
      prose("規則很好記：<strong>球類和兩邊對抗的比賽用 play</strong>（play basketball、play badminton）；<strong>不用球、自己練的運動、武術和田徑項目用 do</strong>（do yoga、do taekwondo、do the high jump）；<strong>字尾是 -ing、要「去某個地方」做的活動用 go</strong>（go swimming、go hiking）。",
        "最常錯的一點：<strong>play 後面的球類運動不加 the</strong>——play basketball，不是 play the basketball；樂器才加 the（play the piano）。另外 exercise 本身就是動詞：I exercise every day.，也可以說 I do some exercise.。")
      + tbl([
        ["play basketball", "I play basketball after school.", "我放學後打籃球。"],
        ["play baseball", "My brother plays baseball on weekends.", "我哥哥週末打棒球。"],
        ["play badminton", "Let's play badminton in the park.", "我們去公園打羽毛球吧。"],
        ["play table tennis", "Do you want to play table tennis?", "你想打桌球嗎？"],
        ["play soccer", "We played soccer in PE class.", "我們體育課踢足球。"],
        ["do yoga", "My mom does yoga every morning.", "我媽媽每天早上做瑜伽。"],
        ["do taekwondo", "I do taekwondo twice a week.", "我一星期練兩次跆拳道。"],
        ["do gymnastics", "She does gymnastics at school.", "她在學校練體操。"],
        ["do the high jump", "He did the high jump on sports day.", "他運動會參加跳高。"],
        ["do some exercise", "I do some exercise before bed.", "我睡前做一點運動。"],
        ["go swimming", "Let's go swimming this weekend.", "這個週末去游泳吧。"],
        ["go jogging", "My dad goes jogging every evening.", "我爸爸每天傍晚去慢跑。"],
        ["go hiking", "We went hiking on Yangmingshan.", "我們去陽明山健行。"],
        ["go skiing", "They go skiing in Japan every winter.", "他們每年冬天去日本滑雪。"],
        ["go bowling", "Do you want to go bowling on Friday?", "星期五要不要去打保齡球？"],
      ], ["搭配", "例句", "中文"]), soft=True)
    + sec("聊運動的 15 個常用句型",
      prose("自我介紹、英文日記、口說考試最常出現的運動句子都在這裡。<strong>like 後面接 V-ing</strong>（I like playing basketball.）、<strong>be good at 後面也接 V-ing 或名詞</strong>（I'm good at swimming.）——這兩個句型是國中段考的常客。想用英文介紹自己的興趣，接著看 <a href=\"/english-self-introduction-kids/\">孩子的英文自我介紹</a>。")
      + tbl([
        ["What sports do you like?", "你喜歡什麼運動？", "聊運動的第一句"],
        ["What's your favorite sport?", "你最喜歡的運動是什麼？", "favorite 是美式拼法；英式拼 favourite"],
        ["I like playing basketball.", "我喜歡打籃球。", "like + V-ing；也可以說 I like to play basketball."],
        ["I'm good at swimming.", "我很會游泳。", "be good at + V-ing 或名詞"],
        ["I'm not very good at sports.", "我不太擅長運動。", "客氣地說自己不擅長"],
        ["How often do you exercise?", "你多久運動一次？", "回答 Three times a week.（一星期三次。）"],
        ["I go jogging every morning.", "我每天早上去慢跑。", "go + V-ing 的運動"],
        ["Which team do you support?", "你支持哪一隊？", "美式口語也說 Which team are you rooting for?"],
        ["Who won the game?", "誰贏了比賽？", "won 是 win 的過去式"],
        ["What's the score?", "比數多少？", "問比賽進行中的比數"],
        ["We won three to one.", "我們三比一贏了。", "3:1 唸 three to one"],
        ["It was a tie.", "平手。", "英式說 It was a draw."],
        ["Do you want to play badminton with us?", "要不要跟我們一起打羽毛球？", "邀請別人一起玩"],
        ["I hurt my ankle playing soccer.", "我踢足球扭到腳踝。", "運動受傷的說法"],
        ["Let's warm up first.", "我們先熱身吧。", "運動前熱身；運動後伸展是 stretch"],
      ], ["英文", "中文", "什麼時候用"]))
    + sec("美式和英式不一樣的運動英文",
      prose("同一個運動，美國和英國常常用不同的字。台灣的英文課本以美式為主，但看英超足球、溫布頓網球的轉播會聽到英式說法。兩邊都看得懂最好；自己寫的時候，<strong>同一篇文章裡統一用一種</strong>。")
      + tbl([
        ["soccer", "football", "足球"],
        ["sneakers", "trainers", "運動鞋"],
        ["tie", "draw", "平手"],
        ["track and field", "athletics", "田徑"],
        ["overtime", "extra time", "延長賽"],
        ["field", "pitch", "足球場"],
        ["PE／gym class", "PE", "體育課"],
      ], ["美式", "英式", "中文"]), soft=True)
    + sec("運動英文練習",
      prose("先不看表，把下面十題填完再對答案。每格填一個字。",
        "1. I ______ basketball after school every day.（我每天放學後打籃球。）",
        "2. My sister ______ yoga on Sundays.（我姊姊每週日做瑜伽。）",
        "3. Let's go ______ this weekend. It's so hot!（這個週末去游泳吧，好熱！）",
        "4. The ______ blew the whistle.（裁判吹了哨子。）",
        "5. We won the game three ______ one.（我們三比一贏了比賽。）",
        "6. It's two to two. It's a ______.（二比二，平手。）",
        "7. She won a gold ______ at the Olympics.（她在奧運贏得一面金牌。）",
        "8. On your marks, get ______, go!（各就各位，預備，跑！）",
        "9. I'm good at ______.（我很會跑步。）",
        "10. In British English, soccer is called ______.（英式英語把 soccer 叫做什麼？）",
        "<strong>答案：</strong>1. play　2. does　3. swimming　4. referee　5. to　6. tie　7. medal　8. set　9. running　10. football",
        "想印出來當學習單：本頁最上面那張 120 個單字的對照表有免費的 A4 列印版 PDF（在第一張表上方的下載區），貼在書桌前，或讓孩子遮住中文那一欄自我測驗。"))
    + sec("運動英文常見問題", faq([
      ("「運動」的英文是 sport 還是 exercise？", "sport 是有規則、會比賽的運動項目：Basketball is a sport.；exercise 是為了健康而活動身體：I exercise every day.。說「我喜歡運動」：喜歡打球、看比賽用 I like sports.；喜歡活動身體用 I like to exercise.。泛指運動時 sports 用複數。"),
      ("play、do、go 怎麼分？", "球類和兩邊對抗的比賽用 play（play tennis）；不用球、自己練的運動和武術用 do（do yoga、do karate）；字尾是 -ing、要去某個地方做的活動用 go（go swimming、go skiing）。play 後面的球類不加 the。"),
      ("足球英文是 soccer 還是 football？", "美國、加拿大說 soccer，因為他們的 football 是美式足球；英國和大多數國家說 football。台灣的課本以美式為主，寫 soccer；跟英國人聊、看英超時用 football。兩個字都對，看對象。"),
      ("羽毛球、桌球英文怎麼說？", "羽毛球是 badminton，球本身叫 shuttlecock，口語叫 birdie。桌球是 table tennis，口語說 ping-pong；桌球拍美式叫 paddle，英式叫 bat。"),
      ("比賽時「加油」英文怎麼說？", "現場幫選手加油喊 Go, go, go! 或 Go + 隊名、名字（Go, Taiwan!）；比賽前鼓勵說 Good luck! 或 You can do it!。更多鼓勵的說法見 <a href=\"/cheer-up-english/\">加油英文</a>。"),
      ("孩子怎麼學運動英文最有效？", "從他自己玩的運動開始：每天用一句話說體育課做了什麼（We played dodgeball today.）；看比賽時一起問 What's the score?；運動會前把 relay race、tug-of-war 這幾個字唸熟。表留著查，句子天天用。"),
    ]), soft=True)
    + cta("會說 play basketball 不難，難的是放學後真的用英文聊一場球賽。我們的小班課讓孩子用英文介紹自己最愛的運動、說出比數和輸贏，講到不用想。")),
  faq_n=6)

# ---- spec-driven pages (2026-10-16): one JSON file per page in tools/data/topic_pages/ ----
# Lets a page be drafted as data (sections of prose / grouped tables / a table / FAQ + a closing
# line) instead of Python. Schema: slug, published, target, h1, title, desc, hero, sections[], cta,
# optional index. Each section: title (H2, may hold <em>), optional prose[] (HTML allowed: strong,
# em, internal links), heads[] + groups[{name, rows}] or rows[] (table cells are plain text, escaped),
# optional html (raw block after the prose), optional html_top (raw block right under the H2, before
# the prose — e.g. the surname lookup box — hand-maintained in the spec JSON: when the 100-surname table changes, update it too), optional after[] (prose under the table), optional
# faq[[q, a]], optional soft (bool), optional cls (extra <section> class for the page's own css).
# Page-level optional: cta_h2, font_href (Google Fonts CSS, this page only), css (inline <style>).
# The FIRST section's tables become the chart + A4 PDF (build_chart_images SPECS / build_chart_pdfs PDFS).
SPEC_DIR = os.path.join(SITE, "tools/data/topic_pages")

def from_spec(spec):
    out = []
    for i, s in enumerate(spec["sections"]):
        inner = (s.get("html_top") or "") + (prose(*s["prose"]) if s.get("prose") else "")
        if s.get("html"):
            inner += s["html"]
        kw = dict(spec=True, m3=s.get("phone_cols") != 3)   # "phone_cols": 3 keeps all three on phones
        if s.get("groups"):
            inner += grouped([(g["name"], g["rows"]) for g in s["groups"]], s["heads"], **kw)
        if s.get("rows"):
            inner += tbl(s["rows"], s["heads"], **kw)
        if s.get("after"):
            inner += prose(*s["after"])
        if s.get("faq"):
            inner += faq([(q, a) for q, a in s["faq"]])
        h = sec(s["title"], inner, soft=s.get("soft", i % 2 == 1))
        if s.get("cls"):        # a page-specific hook for the spec's own css (e.g. the cursive column)
            h = h.replace('<section class="section', f'<section class="{s["cls"]} section', 1)
        out.append(h)
    out.append(cta(spec["cta"], spec.get("cta_h2") or "單字背起來了，用得出來嗎？", btns=spec.get("cta_btns")))
    return "".join(out)

if os.path.isdir(SPEC_DIR):
    for _fn in sorted(os.listdir(SPEC_DIR)):
        if not _fn.endswith(".json"):
            continue
        _sp = json.load(open(os.path.join(SPEC_DIR, _fn), encoding="utf-8"))
        PAGES[_sp["slug"]] = dict(
            published=_sp["published"], target=_sp["target"], index=_sp.get("index", 0.5),
            h1=_sp["h1"], title=_sp["title"], desc=_sp["desc"], hero=_sp["hero"],
            body=(lambda sp=_sp: from_spec(sp)), own_ld=bool(_sp.get("jsonld")),
            hero_art=_sp.get("hero_art"), hero_chips=_sp.get("hero_chips"), hero_tool=_sp.get("hero_tool"),
            faq_n=sum(len(x.get("faq", [])) for x in _sp["sections"]),
            head_extra=(('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
                         f'<link rel="stylesheet" href="{_sp["font_href"]}">') if _sp.get("font_href") else "")
                       + (f'<style>{_sp["css"]}</style>' if _sp.get("css") else "")
                       # a page-level node of the spec's own (e.g. the worksheet maker's WebApplication):
                       # seo_build then leaves it as the page type instead of injecting an Article
                       + (f'<script type="application/ld+json">{json.dumps(_sp["jsonld"], ensure_ascii=False, separators=(",", ":"))}</script>'
                          if _sp.get("jsonld") else ""))

def collides(slug, target):
    """Refuse to create a second page for a keyword the site already targets.

    Twice in one session I built a page that duplicated an existing one that was
    already ranking (/english-abbreviations/ vs /english-abbreviations-guide/ at
    pos 8.2, /numbers-1-100-english/ vs /english-numbers-guide/ at 9,416 impressions).
    Two pages on one term compete with each other, and the new URL has no history —
    so the richer content belongs on the URL that already ranks.
    """
    import glob as _g
    hits = []
    for f in _g.glob(os.path.join(SITE, "*/index.html")):
        other = os.path.basename(os.path.dirname(f))
        if other == slug:
            continue
        head = open(f, encoding="utf-8").read()[:6000]
        m = re.search(r"<title>(.*?)</title>", head, re.S)
        if m and target and target in m.group(1):
            hits.append(other)
    return hits


def render(slug, cfg):
    shell = open(SHELL, encoding="utf-8").read()
    url = f"{ORIGIN}/{slug}/"
    head = shell.split("</head>")[0]
    head = re.sub(r"<title>.*?</title>", f"<title>{cfg['title']}</title>", head, flags=re.S)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="{cfg["desc"]}">', head)
    head = re.sub(r'<link rel="canonical" href="[^"]*">',
                  f'<link rel="canonical" href="{url}">', head)
    head = re.sub(r'<meta property="og:title" content="[^"]*">',
                  f'<meta property="og:title" content="{cfg["h1"]}">', head)
    head = re.sub(r'<meta property="og:description" content="[^"]*">',
                  f'<meta property="og:description" content="{cfg["desc"][:110]}">', head)
    head = re.sub(r'<meta property="og:url" content="[^"]*">',
                  f'<meta property="og:url" content="{url}">', head)
    head = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", head, flags=re.S)
    art = {"@context": "https://schema.org", "@type": "Article", "headline": cfg["h1"],
           "description": cfg["desc"][:200], "inLanguage": "zh-Hant-TW",
           "mainEntityOfPage": {"@type": "WebPage", "@id": url},
           "author": {"@type": "Organization", "name": "American English 埃森美語"},
           "publisher": {"@type": "Organization", "name": "American English 埃森美語",
             "logo": {"@type": "ImageObject",
                      "url": ORIGIN + "/assets/img/american-english-banqiao-logo.jpg"}},
           "datePublished": cfg.get("published", "2026-09-14"), "dateModified": cfg.get("published", "2026-09-14")}
    if not cfg.get("own_ld"):              # a page with its own page-level node (spec "jsonld") gets no Article too
        head = head.rstrip() + '\n<script type="application/ld+json">' + \
            json.dumps(art, ensure_ascii=False, separators=(",", ":")) + "</script>\n"
    else:
        head = head.rstrip() + "\n"
    if cfg.get("head_extra"):
        head += cfg["head_extra"] + "\n"

    crumb = f'<div class="breadcrumb reveal"><a href="/">首頁</a> › <a href="/blog/">學習資源</a> › {cfg["target"]}</div>'
    if cfg.get("hero_art"):
        # 2026-11-17: a spec page may bring its own hero picture (inline SVG / HTML) and a few chips;
        # copy on the left, picture on the right, stacked on phones. The page's own css styles .tk-*.
        chips = "".join(f'<span class="chip">{c}</span>' for c in cfg.get("hero_chips") or [])
        hero = (f'<section class="page-hero tk-hero"><div class="bg-deco"></div><div class="wrap tk-hero-grid">'
                f'<div class="tk-copy">{crumb}<h1 class="reveal d1">{cfg["h1"]}</h1><div class="divider reveal d1"></div>'
                f'<p class="body reveal d2">{cfg["hero"]}</p>'
                + (f'<div class="tk-chips reveal d2">{chips}</div>' if chips else "")
                + (cfg.get("hero_tool") or "")
                + f'</div><div class="tk-art reveal d2">{cfg["hero_art"]}</div></div></section>')
    else:
        hero = (f'<section class="page-hero"><div class="bg-deco"></div><div class="wrap">{crumb}'
                f'<h1 class="reveal d1">{cfg["h1"]}</h1><div class="divider reveal d1"></div>'
                f'{cfg.get("hero_tool") or ""}<p class="body reveal d2">{cfg["hero"]}</p></div></section>')
    # 2026-12-01: spec "hero_tool" = a tool right under the H1, above the hero copy, so it is in the
    # first phone screen (the name converter on /chinese-name-to-english/, tools/build_name_converter.py)
    main = f'<main id="top">{hero}{cfg["body"]()}</main>'

    tail = shell.split("</head>", 1)[1]
    tail = re.sub(r'<main id="top">.*?</main>', lambda m: main, tail, flags=re.S)   # main may hold a script with \u escapes
    tail = re.sub(r"<!-- AE:CHART.*?<!-- AE:CHART.*?end -->\n?", "", tail, flags=re.S)
    tail = re.sub(r"<!-- AE:ROUTE -->.*?<!-- /AE:ROUTE -->\n?", "", tail, flags=re.S)
    out = head + "</head>" + tail
    d = os.path.join(SITE, slug)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(out)
    rows = out.count("<tr>")
    return rows, len(re.findall(r"[一-鿿]", re.sub(r"<[^>]+>", " ", out))) + \
           len(re.findall(r"\b[A-Za-z]{2,}\b", re.sub(r"<[^>]+>", " ", out)))

def add_to_sitemap(slugs):
    sm = os.path.join(SITE, "sitemap.xml")
    xml = open(sm, encoding="utf-8").read()
    anchor = '  <url><loc>https://americanenglish.com.tw/kk-phonetic-chart/</loc>'
    added = 0
    for s in slugs:
        if f"/{s}/</loc>" in xml:
            continue
        xml = xml.replace(anchor, f'  <url><loc>{ORIGIN}/{s}/</loc>'
                          f'<changefreq>monthly</changefreq><priority>0.8</priority></url>\n' + anchor, 1)
        added += 1
    open(sm, "w", encoding="utf-8").write(xml)
    return added

if __name__ == "__main__":
    want = sys.argv[1:] or list(PAGES)
    total_rows = 0
    done = []          # only pages actually rendered go into the sitemap (a typo must not add a 404 URL)
    for s in want:
        if s not in PAGES:
            print(f"  ?? unknown {s}"); continue
        clash = collides(s, PAGES[s].get("target", ""))
        # the guard is for NEW pages: rebuilding a page that already exists (the hub, whose
        # target 英文單字 is a substring of every "X英文單字" title) is not creating a competitor
        if clash and not os.path.isdir(os.path.join(SITE, s)):
            print(f"  !! /{s}/ targets 「{PAGES[s]['target']}」 which these pages already "
                  f"target: {', '.join('/'+c+'/' for c in clash)}")
            print(f"     Check GSC impressions before proceeding — put the richer content on "
                  f"whichever URL already ranks, do not create a competitor.")
            continue
        r, w = render(s, PAGES[s])
        total_rows += r
        done.append(s)
        print(f"  /{s}/  {r:4d} rows  {w:5d} words   (pool index {PAGES[s]['index']})")
    n = add_to_sitemap(done)
    print(f"{total_rows} table rows across {len(done)} pages | sitemap: {n} new URLs")
