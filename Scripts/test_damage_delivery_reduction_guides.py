"""Content/enum consistency checks for delivery-specific reduction references."""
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
    assert len(set(guide_names)) == 50
    overall = guide_names.index('OverallDamageReduction')
    assert guide_names[overall:overall+4] == [
        'OverallDamageReduction', 'DirectDamageReduction',
        'DamageOverTimeReduction', 'PhysicalDamageReduction']
    assert '50개' in stat_text and '49개' in stat_text
    assert '47개' not in stat_text and '48개' not in stat_text
    damage = (GUIDES / 'common/DAMAGE_NODES_FORMULA_GUIDE_KO.html').read_text(encoding='utf-8')
    reduction = block(damage, 'reduction')
    for name in ['DirectDamageReduction', 'DamageOverTimeReduction', 'M전달방식']:
        assert name in reduction, name
    lifecycle = (GUIDES / 'precautions/STAT_MODIFIER_LIFECYCLE_GUIDE_KO.html').read_text(encoding='utf-8')
    assert 'delivery-reduction' in DetailBlocks(lifecycle).blocks
    for phrase in ['Flat 50', 'Independent Damage Reduction', 'Permanent Flat', '공허(Void)']:
        assert phrase in block(lifecycle, 'delivery-reduction'), phrase
    search = (GUIDES / 'common/BLUEPRINT_NODE_SEARCH_KO.html').read_text(encoding='utf-8')
    for name in ['DirectDamageReduction', 'DamageOverTimeReduction']:
        assert name in search, name
    print('PASS: 50 stat entries, reduction ordering/formula/lifecycle and node search references')


if __name__ == '__main__':
    main()
