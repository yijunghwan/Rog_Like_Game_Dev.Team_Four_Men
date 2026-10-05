"""Content/enum consistency checks for delivery-specific incoming damage references."""
import re
from pathlib import Path

from generate_foundation_html_reference import stat_rows
from organize_development_guides import DetailBlocks, block

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ROOT / 'Docs/Guides'


def main():
    source_names = [row[0] for row in stat_rows()]
    stat_text = (GUIDES / 'common/OBJECT_STAT_GUIDE_KO.html').read_text(encoding='utf-8')
    stat_array = stat_text.split('const stats = [', 1)[1].split('];', 1)[0]
    guide_names = re.findall(r"\['([A-Za-z]+)'", stat_array)
    assert guide_names == source_names, (guide_names, source_names)
    assert len(set(guide_names)) == 53
    overall = guide_names.index('OverallDamageReduction')
    assert guide_names[overall:overall+4] == [
        'OverallDamageReduction', 'DirectDamageReduction',
        'DamageOverTimeReduction', 'PhysicalDamageReduction']
    incoming_index = guide_names.index('OverallDamageTakenIncrease')
    assert guide_names[incoming_index:incoming_index+4] == [
        'OverallDamageTakenIncrease', 'DirectDamageTakenIncrease',
        'DamageOverTimeTakenIncrease', 'PhysicalDamageTakenIncrease']
    assert '53개' in stat_text and '52개' in stat_text
    for old_count in ['47개', '48개', '49개', '50개', '51개']:
        assert old_count not in stat_text
    damage = (GUIDES / 'common/DAMAGE_NODES_FORMULA_GUIDE_KO.html').read_text(encoding='utf-8')
    reduction = block(damage, 'reduction')
    for name in ['DirectDamageReduction', 'DamageOverTimeReduction', 'M전달방식']:
        assert name in reduction, name
    incoming = block(damage, 'incoming')
    for name in ['DirectDamageTakenIncrease', 'DamageOverTimeTakenIncrease', 'OverallDamageTakenIncrease', '매 틱', '공허']:
        assert name in incoming, name
    item = (GUIDES / 'nsh/ITEM_ASSET_CREATION_GUIDE_KO.html').read_text(encoding='utf-8')
    for name in ['DirectDamageTakenIncrease', 'DamageOverTimeTakenIncrease', 'DirectDamageReduction', 'DamageOverTimeReduction']:
        assert name in item, name
    lifecycle = (GUIDES / 'precautions/STAT_MODIFIER_LIFECYCLE_GUIDE_KO.html').read_text(encoding='utf-8')
    assert 'delivery-reduction' in DetailBlocks(lifecycle).blocks
    for phrase in ['Flat 50', 'Independent Damage Reduction', 'Permanent Flat', '공허(Void)']:
        assert phrase in block(lifecycle, 'delivery-reduction'), phrase
        assert phrase in block(lifecycle, 'delivery-taken'), phrase
    search = (GUIDES / 'common/BLUEPRINT_NODE_SEARCH_KO.html').read_text(encoding='utf-8')
    for name in ['DirectDamageReduction', 'DamageOverTimeReduction', 'DirectDamageTakenIncrease', 'DamageOverTimeTakenIncrease']:
        assert name in search, name
    print('PASS: 53 stat entries, incoming damage ordering/formula/lifecycle and node search references')


if __name__ == '__main__':
    main()
