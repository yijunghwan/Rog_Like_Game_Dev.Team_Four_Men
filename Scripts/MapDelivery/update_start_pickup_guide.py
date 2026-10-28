"""Document the temporary direct start-room pickup without changing guide controls."""
from pathlib import Path
import re
path=Path(__file__).resolve().parents[2]/'Docs/Guides/environment/MAP_CONTENT_CREATION_GUIDE_KO.html'
text=path.read_text(encoding='utf8')
note='<p class="note" id="start-weapon-pickup"><strong>임시 시작 무기:</strong> 현재 예제 시작방에는 엑스칼리버 픽업 1개가 확정 배치됩니다. 시작 지점 앞쪽 약 150cm에 있으며 다가가서 <strong>F</strong>로 획득합니다. <code>DA_Room_Start_01 → 내부 배치 BP: BP_Layout_Start → StartWeaponReward</code>의 생성할 객체가 기존 <code>BP_Excalibur_Pickup</code>입니다. 시작방 재입장 시 다시 생성되는 임시 테스트 배치입니다.</p>'
if 'id="start-weapon-pickup"' not in text:
    text,count=re.subn(r'(<article id="variant"><h2>[^<]+</h2>)',lambda match:match[1]+note,text,count=1)
    assert count==1,'Variant chapter was not found'
path.write_text(text,encoding='utf8')
print('Start-room direct pickup note updated.')
