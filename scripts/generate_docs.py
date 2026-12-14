"""교사용 웹앱 서류 초안 생성기. Python 3.9+"""
import argparse
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile

UNKNOWN = '[확인 필요]'
ASSETS = Path(__file__).resolve().parents[1] / 'assets'
LAYOUT = ASSETS / 'layout.zip'
EDZIP_TEMPLATE = ASSETS / 'edzip_checklist_template.hwpx'
for prefix, suffix in [('hp', 'paragraph'), ('hs', 'section'), ('hc', 'core'), ('hh', 'head')]:
    ET.register_namespace(prefix, 'http://www.hancom.co.kr/hwpml/2011/' + suffix)
ET.register_namespace('opf', 'http://www.idpf.org/2007/opf/')


def value(v):
    if isinstance(v, list):
        return ', '.join(map(value, v)) or UNKNOWN
    if isinstance(v, bool):
        return '예' if v else '아니요'
    if not isinstance(v, (str, int, float)):
        return UNKNOWN
    return ' '.join(''.join(c for c in str(v) if c.isprintable() or c.isspace()).split()) or UNKNOWN


def eul(word):
    """받침에 맞춰 을/를을 붙인다. 한글로 끝나지 않으면 을(를)로 둔다."""
    last = word[-1:]
    if '가' <= last <= '힣':
        return word + ('을' if (ord(last) - 0xAC00) % 28 else '를')
    return word + '을(를)'


def schedule(item):
    """국외 이전의 시기와 방법을 한 칸으로 합친다. 같은 값이면 한 번만 적는다."""
    if not isinstance(item, dict):
        return item
    timing, method = value(item.get('timing')), value(item.get('method'))
    both = timing if timing == method or method == UNKNOWN else (
        method if timing == UNKNOWN else timing + ' · ' + method)
    return dict(item, schedule=both)


def md(v):
    return html.escape(v, quote=False).replace('|', '&#124;')


def markdown(blocks):
    parts = []
    for b in blocks:
        if isinstance(b, list):
            rows = ['| ' + ' | '.join(map(md, row)) + ' |' for row in b]
            rows.insert(1, '|' + '---|' * len(b[0]))
            parts.append('\n'.join(rows))
        else:
            parts.append(md(b))
    return '\n\n'.join(parts) + '\n'


def kor_date(text):
    """YYYY-MM-DD 형식 날짜를 공문서 표기(YYYY. M. D.)로 바꾼다."""
    m = re.fullmatch(r'(\d{4})-(\d{1,2})-(\d{1,2})', text.strip())
    return f'{m.group(1)}. {int(m.group(2))}. {int(m.group(3))}.' if m else text


def kordoc_hwpx(md_path, out_path, kind):
    """kordoc CLI로 공문서 서식의 HWPX를 생성한다. 성공 시 True 반환."""
    cmd_base = ['kordoc'] if shutil.which('kordoc') else (['npx', '-y', 'kordoc'] if shutil.which('npx') else None)
    if not cmd_base:
        return False
    args = cmd_base + [
        'generate', str(md_path),
        '--preset', '보고서', '--agency', '교육부',
        '--band-color', '#DFE6F7', '--band-text-color', '#000000',
        '--font', 'gothic', '--pt', '10.5', '--line-spacing', '142',
        '--no-end-mark', '--silent', '-o', str(out_path)
    ]
    if kind == '학부모_개인정보_동의서':
        args.extend(['--h2-marker', 'none'])
    try:
        res = subprocess.run(args, capture_output=True, text=True, timeout=90)
        return res.returncode == 0 and out_path.is_file() and out_path.stat().st_size > 0
    except Exception:
        return False


def edzip_checklist_hwpx(out_path, replacements, preview_text):
    """공식 에듀집 '학습지원 소프트웨어 필수기준 체크리스트(공급자용)' HWPX 양식에 값을 채워 저장한다."""
    with zipfile.ZipFile(EDZIP_TEMPLATE) as zin:
        entries = {n: zin.read(n) for n in zin.namelist()}
    sec_xml = entries['Contents/section0.xml'].decode('utf-8')
    for key, val in replacements.items():
        sec_xml = sec_xml.replace('{{' + key + '}}', html.escape(val, quote=False))
    entries['Contents/section0.xml'] = sec_xml.encode('utf-8')
    entries['Preview/PrvText.txt'] = preview_text.encode('utf-8')
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        zout.writestr('mimetype', b'application/hwp+zip', compress_type=zipfile.ZIP_STORED)
        for name, body in entries.items():
            if name == 'mimetype':
                continue
            zout.writestr(name, body)


def xml(node):
    return ET.tostring(node, encoding='utf-8', xml_declaration=True)


def hwpx(path, blocks):
    with zipfile.ZipFile(LAYOUT) as src:
        data = {n: src.read(n) for n in src.namelist()}
    book = ET.fromstring(data['Contents/content.hpf'])
    book[0][0].text = blocks[0][2:]
    data['Contents/content.hpf'] = xml(book)
    section = ET.fromstring(data['Contents/section0.xml'])
    first = section[0]
    table_template = first[1]
    first.remove(table_template)
    hp = '{http://www.hancom.co.kr/hwpml/2011/paragraph}'
    seq = 1

    def paragraph(parent, text, style='0', existing=None):
        nonlocal seq
        p = existing
        if p is None:
            seq += 1
            p = ET.SubElement(parent, hp+'p', id=str(seq), paraPrIDRef='0', styleIDRef='0',
                              pageBreak='0', columnBreak='0', merged='0')
        run = ET.SubElement(p, hp+'run', charPrIDRef=style)
        if text:
            ET.SubElement(run, hp+'t').text = text
        return run

    for i, block in enumerate(blocks):
        if isinstance(block, str):
            style = '2' if block.startswith('## ') else '1' if i == 0 else '0'
            paragraph(section, block.lstrip('# '), style, first if not i else None)
            continue
        run = paragraph(section, '')
        table = ET.fromstring(xml(table_template))
        run.append(table)
        row_template = table[4]
        table.remove(row_template)
        cols = len(block[0])
        widths = {2: [12700, 32660], 3: [10400, 23800, 11160], 4: [9000, 13680, 9000, 13680]}[cols]
        table.attrib.update(id=str(1900000000+i), zOrder=str(i), rowCnt=str(len(block)), colCnt=str(cols))
        total = 0
        for y, row in enumerate(block):
            tr = ET.SubElement(table, hp+'tr')
            lines = max(1 + sum(1 if ord(c)<128 else 2 for c in text)*480//(w-800)
                        for text, w in zip(row, widths))
            height = 800 + 1500*lines
            total += height
            for x, text in enumerate(row):
                cell = ET.fromstring(xml(row_template[0]))
                tr.append(cell)
                cell.attrib.update(header=str(int(y == 0)), borderFillIDRef='7' if not y else '2')
                paragraph(cell[0], text, '3')
                cell[1].attrib.update(colAddr=str(x), rowAddr=str(y))
                cell[2].attrib.update(colSpan='1', rowSpan='1')
                cell[3].attrib.update(width=str(widths[x]), height=str(height))
        table[0].set('height', str(total))
        ET.SubElement(run, hp+'t')
    data['Contents/section0.xml'] = xml(section)
    data['Preview/PrvText.txt'] = markdown(blocks).encode()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as out:
        out.writestr('mimetype', b'application/hwp+zip', compress_type=zipfile.ZIP_STORED)
        for name, body in data.items():
            out.writestr(name, body)


CSS = """body{margin:0 auto;padding:6vh 6vw;max-width:44rem;font:1rem/1.8 system-ui,sans-serif;
color:#203337;word-break:keep-all;overflow-wrap:anywhere}h1{font-size:1.75rem;line-height:1.4}
h2{font-size:1.14rem;color:#13635c;margin:2em 0 .35em;border-top:1px solid #dce8e7;padding-top:1em}
p{margin:.35em 0}@media print{h2{break-after:avoid}body{padding:0}}"""


def webpage(blocks):
    result = ['<!doctype html><html lang="ko"><meta charset="utf-8">',
              '<meta name="viewport" content="width=device-width,initial-scale=1">',
              '<title>'+html.escape(blocks[0][2:])+'</title><style>'+CSS+'</style><body><main>']
    for line in blocks:
        tag = 'h2' if line.startswith('## ') else 'h1' if line.startswith('# ') else 'p'
        result.append(f'<{tag}>{html.escape(line.lstrip("# "))}</{tag}>')
    return '\n'.join(result) + '</main></body></html>'


def details(raw, fields):
    if raw == [] or raw is False:
        return []
    if not isinstance(raw, list):
        raw = [raw]
    return [[('구분', '내용')] + [(label, value(item.get(key) if isinstance(item, dict) else None))
                                  for key, label in fields] for item in raw]


def generate(p, out, hwpx_engine='auto'):
    def get(key):
        return value(p.get(key))

    app, school, goal = get('app_name'), get('school'), get('purpose')
    contact = get('department') + ' · ' + get('contact')
    officer = get('privacy_officer') + ' / ' + contact
    none = p.get('personal_data') is False and p.get('collected_items') == []
    absent = '해당 없음 — 앱에서 개인정보를 수집하지 않습니다.'
    items = '없음' if none else get('collected_items')
    excluded = get('not_collected')
    period = absent if none else get('retention') + ' · 근거 ' + get('basis')
    storage = get('storage')
    if p.get('server_country'):
        storage += ' · ' + get('server_country')
    child = (absent if none else '해당 없음 — 대상이 모두 만 14세 이상입니다.'
             if p.get('under_14') is False else
             '만 14세 미만은 동의가 필요한 경우 법정대리인의 동의를 받고 확인합니다. 절차 및 시점 ' + get('guardian_consent'))
    rights = '학생 또는 법정대리인의 열람·정정·삭제·처리정지 및 동의 철회 요청 창구는 ' + contact + '입니다. '
    rights += absent if none else get('rights')
    safety = get('security')
    common = [('purpose','이용 목적'), ('retention','보유·이용 기간'),
              ('refusal','거부 방법 및 절차'), ('impact','거부 시 불이익')]
    third = details(p.get('third_parties'), [('recipient','제공받는 자'), ('items','제공 항목')] + common)
    processors = details(p.get('processors'), [('name','수탁자'), ('task','위탁 업무'), ('location','서버 위치')])
    ai = p.get('ai_api')
    ai_note = 'AI API 미사용' if ai is False else 'AI API ' + get('ai_api')
    abroad = p.get('overseas_transfers')
    if isinstance(abroad, list):
        abroad = [schedule(item) for item in abroad]
    elif isinstance(abroad, dict):
        abroad = schedule(abroad)
    foreign = details(abroad, [('recipient','이전받는 자'), ('contact','이전받는 자 연락처'),
                               ('country','이전 국가'), ('schedule','이전 시기 및 방법'),
                               ('items','이전 항목')] + common)
    services = '외부 서비스 ' + ('없음' if p.get('external_services') == [] else get('external_services')) + ' · ' + ai_note
    notice = '시행일 ' + get('effective_date') + ' · 변경 안내 방법 ' + get('notice')
    intro = f'{school} · {get("grades")} · {get("url")}'
    login = p.get('login')
    access = {'code':'회원가입 없이 교사가 안내한 참여 코드로 접속합니다.',
              'none':'회원가입이나 로그인 없이 이용합니다.',
              'account':'회원가입 및 로그인 방법은 ' + get('signup') + '입니다.'}.get(str(login), UNKNOWN)
    leave = ('별도 탈퇴 절차 없이 창을 닫아 참여를 끝냅니다.' if login in ('code','none')
             else get('withdrawal'))
    app_type = str(p.get('app_type') or p.get('type') or 'webapp').strip().lower()
    type_meta = {
        'desktop': ('무료 교육용 설치형 프로그램', '프로그램 내 정보(설정) 화면과 배포 안내 페이지에서 약관을 확인할 수 있습니다.'),
        'extension': ('무료 교육용 브라우저 확장 프로그램', '확장 프로그램 옵션 화면과 스토어 안내 페이지에서 약관을 확인할 수 있습니다.'),
        'script': ('무료 교육용 자동화 도구(스크립트)', '도구 안내 화면과 배포 페이지에서 약관을 확인할 수 있습니다.'),
    }
    kind_label, terms_place = type_meta.get(app_type, ('무료 교육용 웹앱', '웹앱 하단에서 약관을 확인할 수 있습니다.'))
    terms = [f'# {app} 이용약관', intro]
    for n, (title, body) in enumerate([
        ('목적', f'{school}에서 운영하는 {kind_label}의 이용 조건을 정합니다.'),
        ('정의', f'서비스는 {eul(app)}, 이용자는 수업에 참여하는 학생과 교사를 뜻합니다.'),
        ('약관의 명시와 개정', terms_place + ' ' + notice),
        ('서비스의 제공', '수업 목적은 다음과 같습니다. ' + goal),
        ('서비스의 중단', '점검이나 장애로 이용이 어려우면 학교에서 중단 사유와 대체 활동을 안내합니다.'),
        ('회원가입' if login=='account' else '참여 방법', access),
        ('회원 탈퇴' if login=='account' else '참여 종료', leave + ' 문의는 ' + contact + '로 해 주세요.'),
        ('이용자의 의무', '다른 사람의 정보를 입력하거나 허락 없이 다른 사람의 기록을 열람하지 않습니다.'),
        ('저작권', '작성한 자료의 저작권은 원저작자에게 있습니다. 다른 사람의 자료를 공유할 때는 이용 권한을 확인합니다.'),
        ('책임 범위', '운영자는 장애나 오류를 확인하면 복구에 힘쓰며 법령에 따른 책임을 집니다.'),
        ('분쟁 해결', '이용 중 문제가 생기면 학교에 알려 주세요. 당사자가 협의하고 해결이 어려우면 관계 법령에 따릅니다.')
    ], 1):
        terms.extend([f'## 제{n}조 {title}', body])

    if not foreign and get('no_transfer_reason') != UNKNOWN:
        services += ' · 국외 이전이 없는 이유 ' + get('no_transfer_reason')
    privacy = [f'# {app} 개인정보 처리방침', intro, '## 제1조 처리 목적', goal,
               '## 제2조 처리·보유 기간', period, '저장 위치 ' + storage,
               '## 제3조 처리하는 항목', '수집 항목 ' + items, '미수집 항목 ' + excluded, services]
    refs = {}
    for title, tables, negative in [
        ('제3자 제공', third, '개인정보를 제3자에게 제공하지 않습니다.'),
        ('개인정보 처리 위탁', processors, '개인정보 처리를 위탁하지 않습니다.'),
        ('국외 이전', foreign, '개인정보를 국외로 이전하지 않습니다.')]:
        if not tables:
            privacy.append(negative)
            refs[title] = '제3조'
    for i, (title, tables) in enumerate([('제3자 제공', third), ('개인정보 처리 위탁', processors),
                                         ('국외 이전', foreign)], 2):
        if tables:
            refs[title] = f'제3조의{i}'
            privacy.append(f'## 제3조의{i} {title}')
            if i == 4:
                privacy.append('이전 근거 · ' + get('transfer_basis') + ' (개인정보 보호법 제28조의8)')
            for n, table in enumerate(tables, 1):
                lines = [k+' · '+v for k,v in table[1:]]
                if len(tables) > 1:
                    lines[0] = f'{n}) ' + lines[0]
                privacy.extend(lines)
    for n, (title, body) in enumerate([
        ('만 14세 미만 아동 보호', child), ('개인정보 파기', absent if none else get('destruction')),
        ('안전성 확보조치', safety), ('정보주체의 권리와 행사 방법', rights),
        ('개인정보 보호책임자 및 담당 부서', officer), ('처리방침 변경', notice)
    ], 4):
        privacy.extend([f'## 제{n}조 {title}', body])
    footer = f"""<style>
.tad-footer{{display:flex;flex-wrap:wrap;gap:.6rem 1.3rem;align-items:center;padding:1.25rem;
background:#f2f7f6;color:#294442;font: .93rem/1.65 system-ui,sans-serif;overflow-wrap:anywhere}}
.tad-footer a{{color:#075b56;text-underline-offset:.23em}}.tad-footer span{{flex:1 1 19rem}}
</style>
<footer class="tad-footer"><strong>{html.escape(school)}</strong>
<a href="terms.html">이용약관</a><a href="privacy.html"><b>개인정보 처리방침</b></a>
<span>개인정보 보호책임자 / 담당 부서 {html.escape(officer)}<br>학교 문의처 {html.escape(contact)}</span></footer>"""
    consent = ['# 가정통신문 · 학부모 개인정보 동의서', intro,
               f'학부모님께, 수업에서 {eul(app)} 사용하려 합니다. 활동 목적은 다음과 같습니다. ' + goal,
               '학교 문의처: ' + contact, '## ① 개인정보 수집·이용 동의']
    choice = '□ 동의합니다     □ 동의하지 않습니다'
    collect_rows = [('구분','내용'), ('목적', goal), ('수집 항목', items), ('미수집 항목', excluded),
                    ('보유 기간', period), ('거부 권리 및 불이익', absent if none else '동의를 거부할 수 있습니다. '+get('refusal_consequence')),
                    ('미동의 시 대체 참여', absent if none else get('alternative'))]
    if not none:
        collect_rows.append(('동의 여부', choice))
    consent.append(collect_rows)
    for heading, tables, reason in [('② 제3자 제공 동의', third, '제3자에게 제공하지 않습니다.'),
                                    ('③ 국외 이전 동의', foreign, '국외로 이전하지 않습니다.')]:
        consent.append('## '+heading)
        if not tables:
            consent.append('해당 없음: '+reason)
        for table in tables:
            consent.append(table + [('동의 여부', '동의를 거부할 수 있습니다. ' + choice)])
    consent.append('## ④ 만 14세 미만 법정대리인 동의')
    if none and not third and not foreign:
        consent.append('해당 없음: 이 앱의 개인정보 동의서와 서명은 받지 않습니다.')
    else:
        consent.extend([child, '만 14세 미만은 법정대리인이, 그 외에는 학생 본인이 선택한 내용을 확인하고 서명해 주세요.',
                        [('구분', '기입란', '구분', '기입란'),
                         ('학생 성명', '', '학반', '학년     반'),
                         ('보호자 성명', '', '학생과의 관계', ''),
                         ('보호자 서명', '(서명)', '작성 날짜', '202  년   월   일')]])

    def summary(tables, reason):
        if not tables:
            return '해당 없음: '+reason
        return ' / '.join(' · '.join(v for _,v in t[1:4]) for t in tables)

    provider = value(p.get('provider')) if p.get('provider') else school
    app_url = get('url')
    privacy_url = (app_url.rstrip('/') + '/privacy.html') if app_url.startswith(('http://', 'https://')) else 'privacy.html'
    app_summary = f'{goal} ({get("grades")} 대상 · {access} · {services})'

    def mark(status):
        return ('☑' if status == 'pass' else '□',
                '☑' if status == 'fail' else '□',
                '☑' if status == 'na' else '□')

    def brief(text, limit=48):
        text = ' '.join(text.split())
        return text if len(text) <= limit else text[:limit-1].rstrip() + '…'

    item_specs = [
        ('1-1', '개인정보가 최소한으로 수집되는가?',
         'pass' if items != UNKNOWN else 'unknown',
         f'개인정보 처리방침 제3조 ({"개인정보 미수집 명시" if none else "수집: "+brief(items,36)+" / 미수집: "+brief(excluded,28)})'),
        ('1-2', '개인정보 수집·이용 목적이 기재되어 있는가?',
         'pass' if goal != UNKNOWN else 'unknown',
         f'개인정보 처리방침 제1조 ({brief(goal, 44)})'),
        ('1-3', '개인정보 수집항목, 보유기간 등이 기재되어 있는가?',
         'pass' if period != UNKNOWN and (none or items != UNKNOWN) else 'unknown',
         f'개인정보 처리방침 제2조·제3조 ({brief(period if none else items+" · "+period, 48)})'),
        ('2-1', '개인정보 안전성 확보에 필요한 조치 사항이 기재되어 있는가?',
         'pass' if access != UNKNOWN and safety != UNKNOWN else 'unknown',
         f'개인정보 처리방침 제6조 ({brief(safety, 48)})'),
        ('3-1', '열람·정정·삭제·처리정지 절차가 안내되어 있는가?',
         'pass' if contact != UNKNOWN and (none or get('rights') != UNKNOWN) else 'unknown',
         f'개인정보 처리방침 제7조 ({brief(absent if none else "창구: "+contact+" · "+get("rights"), 52)})'),
        ('4-1', '만 14세 미만 아동의 법정대리인 동의 절차가 마련되어 있는가?',
         'na' if (none or p.get('under_14') is False) else ('pass' if child != UNKNOWN else 'unknown'),
         f'개인정보 처리방침 제4조 ({brief(child, 52)})'),
        ('5-1', '개인정보 보호책임자 관련 정보가 안내되어 있는가?',
         'pass' if officer != UNKNOWN else 'unknown',
         f'개인정보 처리방침 제8조 ({brief(officer, 48)})'),
        ('5-2', '개인정보 제3자 제공에 관한 정보가 기재되어 있는가? (필요시)',
         'na' if p.get('third_parties') == [] else ('pass' if third else 'unknown'),
         f'개인정보 처리방침 {refs["제3자 제공"]} ({brief(summary(third, "제3자 제공 없음 명시"), 52)})'),
        ('5-3', '개인정보 위·수탁관계에 관한 정보가 기재되어 있는가? (필요시)',
         'na' if (p.get('processors') == [] and not foreign) else ('pass' if (processors or foreign) else 'unknown'),
         f'개인정보 처리방침 {refs["개인정보 처리 위탁"]}{"·"+refs["국외 이전"]+"(국외이전)" if foreign else ""} ({brief(summary(processors, "처리위탁 없음 명시"), 48)})'),
    ]

    edzip_repl = {
        'APP_NAME': app,
        'PROVIDER': provider,
        'APP_URL': app_url,
        'APP_SUMMARY': app_summary,
        'PRIVACY_URL': f'{privacy_url} (증빙: {get("evidence")})',
        'CHECKED_DATE': kor_date(get('checked_date')),
        'CONTACT': contact,
    }
    rows = [('항목', '세부 내용', '충족', '미충족', '해당 없음', '증빙')]
    for code, desc, status, evid in item_specs:
        c_pass, c_fail, c_na = mark(status)
        edzip_repl['PASS_' + code] = c_pass
        edzip_repl['FAIL_' + code] = c_fail
        edzip_repl['NA_' + code] = c_na
        edzip_repl['EVID_' + code] = evid
        rows.append((code, desc, c_pass, c_fail, c_na, evid))

    check = ['# 학습지원 소프트웨어 필수기준 체크리스트(공급자용)',
             '## □ 제품/서비스 개요',
             [('제품/서비스명', app, '공급자', provider),
              ('접속경로', app_url, '대상 · 정규 교과', f'{get("grades")} · 정규 교과 {get("regular_curriculum")}'),
              ('주요 내용 및 기능·특장점', app_summary, '만 14세 미만 포함', get('under_14'))],
             '## □ 개인정보보호 기준 충족여부', rows,
             f'※ 개인정보처리방침 확인 방법 : {privacy_url} (증빙: {get("evidence")})',
             '국외 이전 별도 확인: '+('처리방침 제3조의4 및 동의서 ③' if foreign else '해당 없음(국외 이전 없음)'),
             '## □ 작성일 및 문의처',
             [('작성일', kor_date(get('checked_date'))), ('문의처', contact)],
             '## 참고 · 학운위 심의 4단계',
             '1단계(서식 1) 의견 수렴: 정규 교과에서 학생 개인정보(로그인·기록 저장 포함)를 처리하거나 교과 성취기준 학습콘텐츠를 제공하면 심의 대상임',
             '2단계(서식 2·3) 기준 확인 및 결재: 에듀집 자료와 실제 기능을 대조해 심의안을 결재받으며 미충족 항목은 사용 전 보완함',
             '3단계(서식 4) 안건 상정 및 심의: 회의 7일 전까지 공고·송부하며 개발 교사는 해당 안건 심의·의결에서 제척됨',
             '4단계(서식 6) 선정 확정: 심의 결과를 학교장에게 이송해 확정하며 개인정보 동의는 심의와 별도로 진행함']
    out.mkdir(parents=True, exist_ok=True)
    engines_used = set()
    for stem, blocks in [('terms',terms), ('privacy',privacy), ('학부모_개인정보_동의서',consent), ('심의_체크리스트',check)]:
        md_path = out/(stem+'.md')
        md_text = markdown(blocks)
        md_path.write_text(md_text, encoding='utf-8')
        if stem in ('terms','privacy'):
            (out/(stem+'.html')).write_text(webpage(blocks), encoding='utf-8')
        elif stem == '심의_체크리스트' and EDZIP_TEMPLATE.is_file():
            edzip_checklist_hwpx(out/(stem+'.hwpx'), edzip_repl, md_text)
            engines_used.add('edzip-template')
        else:
            hwpx_path = out/(stem+'.hwpx')
            used_kordoc = False
            if hwpx_engine in ('auto', 'kordoc'):
                used_kordoc = kordoc_hwpx(md_path, hwpx_path, stem)
                if hwpx_engine == 'kordoc' and not used_kordoc:
                    raise RuntimeError('kordoc으로 HWPX를 생성하지 못했습니다. Node.js 20+와 kordoc(npx kordoc) 환경을 확인하세요.')
            if used_kordoc:
                engines_used.add('kordoc')
            else:
                hwpx(hwpx_path, blocks)
                engines_used.add('builtin')
    (out/'footer_snippet.html').write_text(footer, encoding='utf-8')
    return ', '.join(sorted(engines_used))


def normalize(profile):
    """스타터 하네스의 중첩 필드를 문서용으로 정리한다."""
    p = dict(profile)
    for section, aliases in [
        ('school', {'name':'school'}), ('app', {'name':'app_name', 'type':'app_type'}),
        ('audience', {'users':'grades'}), ('school_review', {}),
        ('data', {'collected':'collected_items','storage_location':'storage',
                  'retention_period':'retention','deletion_method':'destruction'})]:
        group = profile.get(section)
        if isinstance(group, dict):
            for k,v in group.items():
                p[aliases.get(k,k)] = v
    ai = profile.get('ai')
    if isinstance(ai, dict):
        p['ai_api'] = None
        if ai.get('uses_api') is False:
            p['ai_api'] = False
        elif ai.get('uses_api') is True:
            p['ai_api'] = value(ai.get('service'))+' · 전송 항목 '+value(ai.get('items'))
    if p.get('third_party_provided') is False and not p.get('third_parties'):
        p['third_parties'] = []
    elif not p.get('third_parties'):
        p['third_parties'] = None
    services = profile.get('external_services')
    if isinstance(services, list):
        services = [s if isinstance(s,dict) else {'name':s} for s in services]
        p['external_services'] = [value(s.get('name'))+' ('+value(s.get('server_country'))+')' for s in services]
        p['processors'] = [dict(s, location=s.get('server_country') if s.get('is_processor') is True else UNKNOWN)
                           for s in services if s.get('is_processor') is not False]
        p['overseas_transfers'] = [
            dict(s, country=s.get('server_country'), timing=s.get('timing',s.get('transfer_time_method')),
                 method=s.get('method',s.get('transfer_time_method')), purpose=s.get('purpose',s.get('task')),
                 retention=s.get('retention_period'), refusal=s.get('refusal_method'), impact=s.get('refusal_consequence'),
                 recipient=s.get('recipient') if s.get('overseas_transfer') is True else UNKNOWN)
            for s in services if s.get('overseas_transfer') is not False]
    uncertain_transfer = (p.get('foreign_server') is True or p.get('ai_api') not in (False, None, '')) and value(p.get('no_transfer_reason')) == UNKNOWN
    if uncertain_transfer and p.get('overseas_transfers') == []:
        p['overseas_transfers'] = None
    if p.get('personal_data') is False and (p.get('collected_items') or p.get('third_parties') != []
                                            or p.get('overseas_transfers') != []):
        p['personal_data'] = None
    return p


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', required=True, type=Path)
    parser.add_argument('--out', type=Path, default=Path('generated-docs'))
    parser.add_argument('--hwpx-engine', choices=['auto', 'kordoc', 'builtin'], default='auto',
                        help='HWPX 생성 엔진 (기본 auto: kordoc 우선, 미설치 시 내장 생성기 사용)')
    args = parser.parse_args()
    profile = json.loads(args.profile.read_text(encoding='utf-8-sig'))
    if not isinstance(profile, dict):
        parser.error('프로필은 JSON 객체여야 합니다.')
    engine = generate(normalize(profile), args.out, hwpx_engine=args.hwpx_engine)
    print('초안 저장 위치', args.out.resolve())
    print('HWPX 엔진', engine)
    for stem in ['terms', 'privacy', '학부모_개인정보_동의서', '심의_체크리스트']:
        file = args.out/(stem+'.md')
        print(file.name, UNKNOWN, file.read_text(encoding='utf-8').count(UNKNOWN))
