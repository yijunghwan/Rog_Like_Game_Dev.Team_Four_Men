"""Refresh only the portal entry for the independently authored map guide."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'Scripts'))
import organize_development_guides as portal

guide=ROOT/'Docs/Guides/environment/MAP_CONTENT_CREATION_GUIDE_KO.html'
text=guide.read_text(encoding='utf-8')
text=text.replace('<nav aria-label="문서 도구">','<nav class="guide-nav" aria-label="문서 도구">')
text=text.replace('액터 원래 맵 문맥','객체의 원래 맵 문맥').replace('액터 원래 방 전투','객체의 원래 방 전투 관리자')
text=text.replace('선행 웨이브 종료','선행 웨이브 완료')
text=text.replace('주기 피해·지연 소환은 실행 직전에도 원래 문맥의 유효성을 확인합니다.','주기 피해·지연 소환은 실행 직전에도 진행 관리자의 <strong>원래 맵 문맥 사용 가능</strong>(CanUseMapContext)을 검사합니다.')
guide.write_text(text,encoding='utf-8')
portal.GUIDE_HOME.write_text(portal.portal_index(),encoding='utf-8')
print('Updated map guide and portal entry only')
