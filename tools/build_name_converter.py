#!/usr/bin/env python3
"""Chinese name -> passport spelling converter for /chinese-name-to-english/ (2026-12-01).

Why: the page gets ~60,000 Google impressions a week for 中文名字翻英文 at 0.17% CTR. Searchers want to type
their name and see the passport spelling; the page only had tables and a surname lookup.

What this writes:
  assets/name-pinyin.json    character -> toneless reading ("chen"; "le|yue" for NAME_READINGS), ü as "v"; fetched by the tool on
                             first use only (the whole basic CJK block, ~20,900 characters)
  tools/data/topic_pages/chinese-name-to-english.json   "hero_tool": the converter block under the H1

Surnames come from the page's own 100-surname table (its Hanyu / Wade-Giles cells and the Taiwan
passport spelling), so the tool and the table always agree; other surnames use SURNAME_READING, then
the most common reading. Given-name characters with several readings get a picker.

Needs pypinyin only to rebuild the JSON (pip install pypinyin in any venv):
    PYPINYIN_PY=/path/to/venv/bin/python python3 tools/build_name_converter.py
then: python3 tools/build_vocab_topic_pages.py chinese-name-to-english && python3 tools/seo_build.py
"""
import json, os, re, subprocess, sys

SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = os.path.join(SITE, "tools/data/topic_pages/chinese-name-to-english.json")
DATA = os.path.join(SITE, "assets/name-pinyin.json")

# Surnames whose surname reading differs from the character's most common reading (not in the 100 table)
SURNAME_READING = {"曾": "zeng", "單": "shan", "单": "shan", "仇": "qiu", "區": "ou", "区": "ou", "查": "zha",
                   "解": "xie", "樂": "yue", "乐": "yue", "朴": "piao", "繁": "po", "蓋": "ge", "盖": "ge",
                   "種": "chong", "种": "chong", "秘": "bi", "覃": "qin", "召": "shao", "員": "yun", "员": "yun",
                   "那": "na", "黑": "he", "盛": "sheng", "華": "hua", "华": "hua", "任": "ren", "紀": "ji",
                   "纪": "ji", "沈": "shen", "翟": "zhai", "藏": "zang", "尉": "wei", "車": "che", "车": "che",
                   "長": "chang", "长": "chang", "重": "chong", "折": "she", "說": "yue", "隗": "wei"}
# Given-name characters whose second reading is really used in names; every other character gets its most
# common reading only (the full dictionary offered 家 "gu" and 明 "meng"). Taiwan readings first (柏 bo, 莞 wan).
NAME_READINGS = {"樂": "le|yue", "乐": "le|yue", "長": "chang|zhang", "长": "chang|zhang", "行": "xing|hang",
                 "重": "zhong|chong", "朝": "chao|zhao", "覺": "jue|jiao", "觉": "jue|jiao", "傳": "chuan|zhuan",
                 "传": "chuan|zhuan", "茜": "qian|xi", "柏": "bo|bai", "莞": "wan|guan", "蔚": "wei|yu",
                 "盛": "sheng|cheng", "都": "du|dou", "宿": "su|xiu", "曾": "zeng|ceng", "單": "dan|shan",
                 "单": "dan|shan", "解": "jie|xie", "降": "jiang|xiang", "賁": "ben|bi"}
COMPOUND = {"歐陽": "ou yang", "欧阳": "ou yang", "范姜": "fan jiang", "張簡": "zhang jian", "张简": "zhang jian",
            "司馬": "si ma", "司马": "si ma", "諸葛": "zhu ge", "诸葛": "zhu ge", "上官": "shang guan",
            "東方": "dong fang", "东方": "dong fang", "司徒": "si tu", "皇甫": "huang fu", "夏侯": "xia hou",
            "公孫": "gong sun", "公孙": "gong sun", "慕容": "mu rong", "長孫": "zhang sun", "长孙": "zhang sun",
            "尉遲": "yu chi", "尉迟": "yu chi", "令狐": "ling hu", "西門": "xi men", "西门": "xi men",
            "端木": "duan mu", "宇文": "yu wen", "鍾離": "zhong li", "钟离": "zhong li"}


def build_data():
    py = os.environ.get("PYPINYIN_PY")
    if not py:
        print("  PYPINYIN_PY not set: keeping", os.path.relpath(DATA, SITE)); return
    code = r'''
import json, sys
from pypinyin import pinyin, Style
chars = {chr(c) for c in range(0x4E00, 0xA000)}     # the whole basic CJK block: names use rare characters (堃 喆)
chars.update(sys.argv[1])
out = {}
for c in sorted(chars):
    if not ("一" <= c <= "鿿"): continue
    r = [x for x in pinyin(c, style=Style.NORMAL, heteronym=True)[0] if x.isalpha() and x != c]
    if r: out[c] = r[0]
out.update(json.loads(sys.argv[2]))
print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
'''
    extra = "".join(SURNAME_READING) + "".join(COMPOUND)
    res = subprocess.run([py, "-c", code, extra, json.dumps(NAME_READINGS, ensure_ascii=False)],
                         capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    json.dump(data, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"  {os.path.relpath(DATA, SITE)}: {len(data)} characters, {os.path.getsize(DATA) // 1024} KB")


def surnames(spec):
    """The page's own table: 姓 -> [taiwan, hanyu, wg] (taiwan = the passport spelling the table leads with)."""
    out = {}
    for g in spec["sections"][0]["groups"]:
        for zh, tw, both in g["rows"]:
            m = re.match(r"漢語\s*([^・]+)・WG\s*(.+)", both)
            if not m:
                continue
            first = re.split(r"[（(]", tw)[0].strip()
            note = re.search(r"[（(]也見\s*([^；;）)]+)", tw)
            out[zh] = [first, m.group(1).strip().replace("ü", "v"), m.group(2).strip().replace("ü", "u"),
                       note.group(1).strip() if note else ""]
    return out


CSS = (".nc-box{max-width:640px;margin:4px auto 22px;text-align:left;background:#fff;border-radius:20px;padding:18px 18px 14px;"
       "box-shadow:0 10px 30px rgba(26,39,82,.10),inset 0 0 0 1.5px rgba(28,176,246,.35)}"
       ".nc-h{display:block;font-weight:800;font-size:17px;color:var(--navy);margin:0 0 10px}"
       ".nc-in{width:100%;box-sizing:border-box;font-size:22px;padding:12px 14px;border-radius:14px;border:2px solid #cfe3f5;"
       "background:#F7FBFF;color:var(--navy);font-family:inherit;min-height:52px}"
       ".nc-in:focus{outline:none;border-color:var(--blue);background:#fff}"
       ".nc-out{margin-top:12px;display:grid;gap:8px}"
       ".nc-r{display:grid;grid-template-columns:1fr auto;align-items:center;gap:4px 10px;background:#F4FAFF;border-radius:14px;padding:10px 12px}"
       ".nc-r small{grid-column:1/-1;font-size:13px;font-weight:700;color:#475569}"
       ".nc-r b{font-family:Inter,system-ui,sans-serif;font-size:20px;letter-spacing:.3px;color:var(--navy);word-break:break-word}"
       ".nc-r i{grid-column:1/-1;font-style:normal;font-size:13.5px;color:#475569}"
       ".nc-cp{min-height:40px;min-width:64px;border:0;border-radius:999px;background:var(--navy);color:#fff;font-weight:800;font-size:14px;cursor:pointer}"
       ".nc-pk{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;font-size:14px;color:#374151}"
       ".nc-pk label{display:inline-flex;align-items:center;gap:4px}"
       ".nc-pk select{font-size:15px;min-height:40px;border-radius:10px;border:1.5px solid #cfe3f5;padding:0 6px;background:#fff;color:var(--navy)}"
       ".nc-note{font-size:13.5px;line-height:1.7;color:#475569;margin:10px 2px 0}"
       ".nc-note a{color:var(--blue-ink);font-weight:700}")

JS = r"""(function(){var q=document.getElementById('ncq'),o=document.getElementById('ncout'),D=null,S=__SUR__,R=__SR__,C=__COMP__,sent=0,pend=null;
if(!q||!o)return;
function load(){if(D||pend)return pend;pend=fetch('/assets/name-pinyin.json').then(function(r){return r.json()}).then(function(j){D=j;return j}).catch(function(){pend=null});return pend;}
q.addEventListener('focus',load);
function wg(s){var sp={zi:'tzu',ci:'tzu',si:'ssu',zhi:'chih',chi:'chih',shi:'shih',ri:'jih',er:'erh',e:'o',yi:'i',you:'yu',yan:'yen',ye:'yeh',yong:'yung',yu:'yu',yue:'yueh',yuan:'yuan',yun:'yun',ge:'ko',ke:'ko',he:'ho',lv:'lu',nv:'nu'};
if(sp[s])return sp[s];var m=s.match(/^(zh|ch|sh|[bpmfdtnlgkhjqxrzcsyw]?)(.*)$/),i=m[1],f=m[2].replace(/^v/,'u');
var I={b:'p',d:'t',g:'k',z:'ts',c:'ts',zh:'ch',j:'ch',q:'ch',x:'hs',r:'j'}[i];if(I===undefined)I=i;
if(f=='ong')f='ung';else if(f=='iong')f='iung';else if(f=='ian')f='ien';else if(f=='ie')f='ieh';else if(f=='ue')f='ueh';
else if(f=='ui')f=(i=='g'||i=='k')?'uei':'ui';else if(f=='uo')f=/^(g|k|h|sh)$/.test(i)?'uo':'o';else if(f=='e')f=/^(g|k|h)$/.test(i)?'o':'e';
return I+f;}
function hy(s){return s.replace(/^([ln])v/,'$1yu').replace(/v/g,'u');}
function cap(s){return s.charAt(0).toUpperCase()+s.slice(1);}
var picks={};
function run(){var t=(q.value||'').replace(/[^一-鿿]/g,'');if(!t){o.hidden=true;o.innerHTML='';return;}
if(!D){load().then(function(){if(D)run();});o.hidden=false;o.innerHTML='<div class="nc-r"><small>讀取字表中…</small></div>';return;}
var sl=(t.length>=3&&C[t.slice(0,2)])?2:1,sur=t.slice(0,sl),giv=t.slice(sl),hS,wS,tw='';
if(sl==2){var ps=C[sur].split(' ');hS=cap(ps.map(hy).join(''));wS=cap(wg(ps[0]))+'-'+cap(wg(ps[1]));}
else if(S[sur]){hS=cap(hy(S[sur][1].toLowerCase()));wS=cap(S[sur][2].toLowerCase());tw=[S[sur][0]].concat(S[sur][3].split(/[、,，]/)).map(function(x){return x.trim()}).filter(function(x){var l=x.toLowerCase();return x&&l!=hS.toLowerCase()&&l!=wS.toLowerCase()}).join('、');}
else{var rs=R[sur]||((D[sur]||'').split('|')[0]);if(!rs){hS=wS='?';}else{hS=cap(hy(rs));wS=cap(wg(rs));}}
var miss=[],hG=[],wG=[],pk='';
for(var k=0;k<giv.length;k++){var c=giv[k],rr=(D[c]||'').split('|').filter(Boolean);if(!rr.length){miss.push(c);hG.push('?');wG.push('?');continue;}
var r=picks[c+k]&&rr.indexOf(picks[c+k])>-1?picks[c+k]:rr[0];
if(rr.length>1){pk+='<label>'+c+' <select data-k="'+c+k+'">'+rr.map(function(x){return '<option'+(x==r?' selected':'')+' value="'+x+'">'+hy(x)+' / '+wg(x)+'</option>'}).join('')+'</select></label>';}
hG.push(hy(r));wG.push(wg(r));}
function fmt(s,g){var gn=g.map(cap).join('-');return {p:(s+(gn?', '+gn:'')).toUpperCase(),n:(gn?gn+' ':'')+s};}
var H=fmt(hS,hG),W=fmt(wS,wG);
var row=function(lab,v,ex){return '<div class="nc-r"><small>'+lab+'</small><b>'+v.p+'</b><button type="button" class="nc-cp" data-v="'+v.p+'">複製</button><i>表格要「名 姓」時：'+v.n+ex+'</i></div>';};
var h=row('威妥瑪拼音（WG）：台灣多數家庭的姓用這種拼法',W,'')+row('漢語拼音：國際標準拼法（ISO 7098）',H,'');
if(tw)h+='<div class="nc-r"><small>這個姓在台灣護照上也常拼成</small><b>'+tw.toUpperCase()+'</b></div>';
if(pk)h+='<div class="nc-pk">一字多音，選對讀音：'+pk+'</div>';
if(miss.length)h+='<div class="nc-r"><small>字表裡沒有：'+miss.join('、')+'，請查領事事務局的系統</small></div>';
o.innerHTML=h;o.hidden=false;
if(!sent&&typeof window.gtag==='function'){sent=1;window.gtag('event','name_convert',{page_path:location.pathname});}}
q.addEventListener('input',run);
o.addEventListener('change',function(e){var s=e.target.closest('select');if(s){picks[s.getAttribute('data-k')]=s.value;run();}});
o.addEventListener('click',function(e){var b=e.target.closest('.nc-cp');if(!b)return;var v=b.getAttribute('data-v');
(navigator.clipboard?navigator.clipboard.writeText(v):Promise.reject()).then(function(){b.textContent='已複製';setTimeout(function(){b.textContent='複製'},1500)},function(){b.textContent=v;});});
})();"""


def build_block(spec):
    sur = surnames(spec)
    js = (JS.replace("__SUR__", json.dumps(sur, ensure_ascii=False, separators=(",", ":")))
            .replace("__SR__", json.dumps(SURNAME_READING, ensure_ascii=False, separators=(",", ":")))
            .replace("__COMP__", json.dumps(COMPOUND, ensure_ascii=False, separators=(",", ":"))))
    return (f'<div class="nc-box reveal d2" id="name-converter"><style>{CSS}</style>'
            '<label class="nc-h" for="ncq">輸入中文姓名，馬上看護照英文拼法</label>'
            '<input class="nc-in" id="ncq" type="text" placeholder="例如：陳怡萱" maxlength="8" autocomplete="off" spellcheck="false">'
            '<div class="nc-out" id="ncout" aria-live="polite" hidden></div>'
            '<p class="nc-note">照讀音一個字一個字轉成英文字母，全部在你的手機上完成，不會送出你的名字。第一次申請可以從四種拼音裡自己選一種；已經有護照的人要沿用舊拼法；'
            '正式申請以<a href="https://www.boca.gov.tw/sp-natr-singleform-1.html" target="_blank" rel="noopener">領事事務局的外文姓名中譯英系統</a>為準。'
            '另外兩種可用的拼音（通用拼音、國音第二式）和複姓、短橫的規定見下方。</p>'
            f'<script>{js}</script></div>'), len(sur)


def main():
    build_data()
    spec = json.load(open(SPEC, encoding="utf-8"))
    spec["hero_tool"], n = build_block(spec)
    json.dump(spec, open(SPEC, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  hero_tool written into {os.path.relpath(SPEC, SITE)} ({n} surnames from the page's table)")


if __name__ == "__main__":
    main()
