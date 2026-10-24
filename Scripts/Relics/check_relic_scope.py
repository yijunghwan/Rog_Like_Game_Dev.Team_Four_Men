"""Check a recorded relic batch baseline without changing project assets."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', required=True)
    parser.add_argument('--expected-new', required=True, type=int)
    parser.add_argument('--expected-branch', default='nsh', help='Authorized current work branch')
    parser.add_argument('--allow-changes', help='JSON list of explicitly authorized relic asset paths')
    parser.add_argument('--output', default='Saved/Relics/scope_check.json')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    baseline = json.loads((root / args.baseline).read_text(encoding='utf-8'))
    allowed = set(json.loads((root / args.allow_changes).read_text(encoding='utf-8'))) if args.allow_changes else set()
    if any(not name.startswith(('Content/Game/Objects/Items/Relics/', 'Content/Game/Art/Items/Relics/')) or not name.endswith('.uasset') for name in allowed):
        raise RuntimeError('Only relic-content assets may be exempted from the baseline')
    changed = [name for name, digest in baseline.items()
               if not (root / name).is_file()
               or hashlib.sha256((root / name).read_bytes()).hexdigest() != digest]
    unexpected = [name for name in changed if name not in allowed]
    if unexpected:
        raise RuntimeError('Protected files changed: ' + ', '.join(unexpected))
    added = sorted(f.relative_to(root).as_posix() for f in (root / 'Content').rglob('*')
                   if f.suffix in ('.uasset', '.umap')
                   and f.relative_to(root).as_posix() not in baseline)
    if len(added) != args.expected_new or any('/Relics/' not in name for name in added):
        raise RuntimeError('Unexpected content additions: ' + str(added))

    def git(*command):
        return subprocess.check_output(['git', *command], cwd=root, text=True).strip()

    branch = git('branch', '--show-current')
    if branch != args.expected_branch:
        raise RuntimeError('Expected '+args.expected_branch+' branch, got '+branch)
    if git('status', '--porcelain', '--', 'Source', 'Config'):
        raise RuntimeError('Source/Config have local changes')
    if git('ls-files', '--', 'ArtSource'):
        raise RuntimeError('ArtSource is tracked')
    if git('check-ignore', 'ArtSource') != 'ArtSource':
        raise RuntimeError('ArtSource ignore is missing')
    git('diff', '--check')
    output = (root / args.output).resolve()
    if not output.is_relative_to(root / 'Saved' / 'Relics'):
        raise RuntimeError('Report must stay in Saved/Relics')
    protected_count = len(baseline) - len(set(baseline).intersection(allowed))
    report = dict(success=True, protected_files=protected_count, new_assets=len(added),
                  branch=branch, artsource_tracked=0, artsource_ignored=True,
                  source_config_clean=True, git_diff_check=True, new_paths=added,
                  authorized_modified=changed)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Protected {protected_count} files; {len(added)} relic assets added; scope OK')


if __name__ == '__main__':
    main()
