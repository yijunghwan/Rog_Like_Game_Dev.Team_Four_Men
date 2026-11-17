"""Compatibility entry point for the shared current UI checks."""
from pathlib import Path
import os,sys,uuid
import unreal as u
P=Path(u.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Acquisition'))
os.environ.setdefault('AR_UI_CASE_RUN','UICheck_'+uuid.uuid4().hex[:12])
os.environ.setdefault('AR_UI_SUITES','inventory,markup')
O=P/'Saved/UIRevisionChecks'/os.environ['AR_UI_CASE_RUN'];O.mkdir(parents=True,exist_ok=True)
os.environ.setdefault('AR_UI_CASE_OUTPUT',str(O))
import test_ui_revision_pie
