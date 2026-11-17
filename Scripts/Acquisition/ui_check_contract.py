"""Stable acceptance cases shared by the runner and the actual PIE checks."""
CASES={
 'hud':['resources','input_glyphs','skill_background','cooldown','effects','background_stable','popup','screen_restore','composition','active_only','empty_skills','buff_only','viewport'],
 'inventory':['primary','detail_categories','coverage','navigation','descriptions','currency_fonts','equipment','capacity'],
 'markup':['styles','compatibility','fallback'],
 'tone':['stat_art','resource_appearance','hud_palette','currency_centering','currency_digits'],
 'followup':['input_font','hp_alignment','inventory_reuse','first_frames','rapid_navigation','stat_sources','source_refresh','independent_sources'],
}
def expected(suites):return {f'{suite}.{name}' for suite in suites for name in CASES[suite]}
def validate(result,run_id,suites,exit_code):
    if exit_code:raise ValueError(f"Process exit {exit_code}: {result.get('error') or 'see process.log'}")
    if result.get('schema')!=1 or result.get('run_id')!=run_id:raise ValueError('Missing or stale run receipt')
    cases=result.get('cases',[]);ids=[x.get('id') for x in cases]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate case IDs')
    if set(ids)!=expected(suites):raise ValueError('Missing/unexpected cases: '+str(expected(suites)^set(ids)))
    if result.get('success') is not True or any(x.get('ok') is not True for x in cases):raise ValueError(result.get('error') or 'Failed case')
    return len(cases)
