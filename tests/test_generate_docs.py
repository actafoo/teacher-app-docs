import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT.parents[1]/'01_스타터_하네스'/'templates'
CONSENT = '학부모_개인정보_동의서'
CHECK = '심의_체크리스트'
FILES = {'footer_snippet.html','terms.md','terms.html','privacy.md','privacy.html',
         CONSENT+'.md',CONSENT+'.hwpx',CHECK+'.md',CHECK+'.hwpx'}


class Documents(unittest.TestCase):
    def profile(self, kind):
        return json.loads((ROOT/'examples'/(kind+'-profile.json')).read_text(encoding='utf-8'))

    def render(self, profile, engine='builtin'):
        folder = tempfile.TemporaryDirectory(dir=ROOT/'tests')
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)/'project-profile.json'
        path.write_text(json.dumps(profile), encoding='utf-8')
        out = path.parent/'result'
        subprocess.run([sys.executable, str(ROOT/'scripts/generate_docs.py'), '--profile', str(path),
                        '--out', str(out), '--hwpx-engine', engine], check=True, capture_output=True)
        self.assertEqual(len(list(out.iterdir())), 9)
        result = {}
        for name in FILES:
            file = out/name
            if file.suffix != '.hwpx':
                result[name] = file.read_text(encoding='utf-8')
                continue
            with zipfile.ZipFile(file) as z:
                self.assertIsNone(z.testzip())
                first = z.infolist()[0]
                self.assertEqual((first.filename,first.compress_type),('mimetype',zipfile.ZIP_STORED))
                self.assertEqual(z.read(first), b'application/hwp+zip')
                self.assertTrue({'version.xml','META-INF/container.xml',
                                 'Contents/content.hpf','Contents/header.xml','Contents/section0.xml',
                                 'Preview/PrvText.txt'}.issubset(z.namelist()))
                parsed = {n:ET.fromstring(z.read(n)) for n in z.namelist() if n.endswith(('.xml','.hpf','.rdf'))}
                for item in parsed['Contents/content.hpf'].findall('.//{*}item'):
                    self.assertIn(item.get('href'), z.namelist())
                section = parsed['Contents/section0.xml']
                header = parsed['Contents/header.xml']
                for kind in ('charPr','paraPr','style','borderFill'):
                    ids = {n.get('id') for n in header.findall('.//{*}'+kind)} | {'4294967295'}
                    for root in (header, section):
                        for node in root.iter():
                            if kind+'IDRef' in node.attrib:
                                self.assertIn(node.get(kind+'IDRef'), ids)
                tables = section.findall('.//{*}tbl')
                self.assertTrue(tables)
                for table in tables:
                    rows = table.findall('{*}tr')
                    self.assertEqual(len(rows),int(table.get('rowCnt')))
                    for row in rows:
                        self.assertLessEqual(len(row),int(table.get('colCnt')))
                result[name] = ' '.join(section.itertext())
                self.assertIn('법정대리인' if name.startswith('학') else '필수기준', result[name])
        for code in '1-1 1-2 1-3 2-1 3-1 4-1 5-1 5-2 5-3'.split():
            self.assertIn(code, result[CHECK+'.hwpx'])
        for key in ['이용약관','개인정보 처리방침','보호책임자','담당 부서','학교 문의처','href="privacy.html"','href="terms.html"']:
            self.assertIn(key, result['footer_snippet.html'])
        self.assertEqual(result['terms.html'].count('<h2>'), 11)
        self.assertIn('제11조 분쟁 해결', result['terms.html'])
        self.assertIn('제9조 처리방침 변경', result['privacy.html'])
        return result

    def test_sample(self):
        docs = self.render(self.profile('sample'))
        self.assertNotIn('[확인 필요]', ''.join(docs.values()))
        self.assertIn('참여 코드', docs['terms.html'])
        self.assertEqual(docs['privacy.html'].count('<h2>'), 11)
        for name in ['privacy.html',CONSENT+'.hwpx',CONSENT+'.md']:
            for text in ['국외 이전','이전받는 자 연락처','거부 방법','거부 시 불이익','db@example.invalid','host@example.invalid']:
                self.assertIn(text,docs[name])
        self.assertIn('제3조의3',docs[CHECK+'.hwpx'])
        self.assertIn('제3조의4(국외이전)',docs[CHECK+'.hwpx'])

    def test_minimal(self):
        docs = self.render(self.profile('minimal'))
        self.assertNotIn('[확인 필요]', ''.join(docs.values()))
        self.assertEqual(docs['privacy.html'].count('<h2>'), 9)
        for text in ['제공하지 않습니다','위탁하지 않습니다','이전하지 않습니다']:
            self.assertIn(text,docs['privacy.html'])
        self.assertIn('해당 없음',docs[CHECK+'.hwpx'])
        self.assertNotIn('□ 동의합니다',docs[CONSENT+'.hwpx'])

    def test_unknown(self):
        docs = self.render({'school':{'contact':'  '}, 'app':{'name':'<script>&'}})
        for name, body in docs.items():
            self.assertIn('[확인 필요]',body,name)
        self.assertNotIn('<script>',docs['terms.html'])
        self.assertNotIn('제공하지 않습니다',docs['privacy.md'])

    def test_third_party(self):
        p = self.profile('sample')
        p.update(third_party_provided=True, third_parties=[dict(recipient='가상 도서관',items=['별명'],
                 purpose='도서 추천',retention='당일',refusal='미동의 표시',impact='추천 제한')])
        docs = self.render(p)
        self.assertEqual(docs['privacy.html'].count('<h2>'),12)
        for file in ['privacy.html',CONSENT+'.hwpx',CHECK+'.hwpx']:
            self.assertIn('가상 도서관',docs[file])

    def test_wording(self):
        docs = self.render(self.profile('minimal'))
        self.assertIn('수업 타이머를 사용하려', docs[CONSENT+'.md'])
        self.assertNotIn('없음 · 해당 없음', docs[CHECK+'.md'])
        docs = self.render(self.profile('sample'))
        self.assertIn('서비스는 독서별 기록장을,', docs['terms.md'])
        self.assertEqual(docs['privacy.md'].count('이전 시기 및 방법 · 기록 저장 시 HTTPS 전송'), 1)
        self.assertIn('2) 이전받는 자 · 가상 구름호스트', docs['privacy.md'])

    @unittest.skipUnless((STARTER/'project-profile.json').is_file(), '스타터 하네스 템플릿 없음')
    def test_starter_template(self):
        docs = self.render(json.loads((STARTER/'project-profile.json').read_text(encoding='utf-8')))
        self.assertEqual(docs['privacy.html'].count('<h2>'), 12)
        for name in ['privacy.md', CONSENT+'.md', CONSENT+'.hwpx']:
            for text in ['이전받는 자 연락처', '이전 시기 및 방법', '거부 방법', '거부 시 불이익', '[확인 필요]']:
                self.assertIn(text, docs[name])
        for text in ['① 개인정보 수집·이용 동의', '② 제3자 제공 동의', '③ 국외 이전 동의',
                     '미수집 항목', '미동의 시 대체 참여', '보호자 성명']:
            self.assertIn(text, docs[CONSENT+'.hwpx'])

    def test_ai_unknown_region(self):
        p = self.profile('minimal')
        p['ai'] = {'uses_api':True,'service':'가상 AI'}
        docs = self.render(p)
        self.assertIn('이전받는 자 연락처',docs[CONSENT+'.hwpx'])
        self.assertIn('[확인 필요]',docs['privacy.html'])

    def test_kordoc_engine(self):
        import shutil
        if not (shutil.which('kordoc') or shutil.which('npx')):
            self.skipTest('kordoc/npx 미설치 환경')
        docs = self.render(self.profile('sample'), engine='kordoc')
        self.assertIn('보호자 서명', docs[CONSENT+'.hwpx'])
        self.assertIn('학습지원 소프트웨어 필수기준 체크리스트(공급자용)', docs[CHECK+'.hwpx'])
        self.assertIn('제품/서비스 개요', docs[CHECK+'.hwpx'])
        self.assertIn('개인정보보호 기준 충족여부', docs[CHECK+'.hwpx'])
        self.assertIn('☑', docs[CHECK+'.hwpx'])

    def test_app_types(self):
        p = self.profile('minimal')
        p['app']['type'] = 'desktop'
        docs = self.render(p)
        self.assertIn('무료 교육용 설치형 프로그램', docs['terms.md'])
        self.assertIn('정보(설정) 화면', docs['terms.md'])
        p2 = self.profile('minimal')
        p2['app']['type'] = 'extension'
        docs2 = self.render(p2)
        self.assertIn('무료 교육용 브라우저 확장 프로그램', docs2['terms.md'])
        self.assertIn('확장 프로그램 옵션 화면', docs2['terms.md'])
