"""Generate derived Markdown offline: python3 -B -m reporting.generate RUN_ID."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

from .artifacts import ROOT,load_run
from .render import assessment_report,evidence_appendix,failure_report

VERSION='human-readable-report-v2'


def write(path,content):
    """Atomic replacement is restricted to the derived reporting namespace."""
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,
                                     prefix='.report-',delete=False) as stream:
        temporary=Path(stream.name)
        try:
            stream.write(content);stream.flush();os.fsync(stream.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True);raise
    temporary.replace(path)


def output_directory(root,run_id):
    root=Path(root).resolve();base=root/'results/reports';directory=base/run_id
    if not base.resolve().is_relative_to(root/'results'):raise ValueError('Reporting root escapes the repository results directory')
    if not directory.resolve().is_relative_to(base.resolve()):raise ValueError('Report output escapes derived namespace')
    directory.mkdir(parents=True,mode=0o700,exist_ok=True)
    return directory


def generate(run_id,*,root=None,evaluation=None):
    data=load_run(run_id,root or ROOT);directory=output_directory(data['root'],run_id)
    outputs={};independent={}
    if data['run']['assessment_complete']:
        outputs['assessment.md']=assessment_report(data,directory)
        outputs['evidence-appendix.md']=evidence_appendix(data,directory)
        from .independent import companion
        outputs['independent-review.md'],independent=companion(data,directory,evaluation)
        if (directory/'failure-summary.md').exists():raise ValueError('Derived directory previously represented a failed run')
    else:
        if (directory/'assessment.md').exists():raise ValueError('Refusing to retain an assessment report for a rejected run')
        outputs['failure-summary.md']=failure_report(data,directory)
    sources={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))}
    provenance=dict(report_format=VERSION,run_id=run_id,source_artifacts=data['source_sha256'],
        reporting_sources=sources,independent_review=independent,
        generated_files={name:sha256(value.encode()).hexdigest() for name,value in outputs.items()})
    for name,value in outputs.items():write(directory/name,value)
    write(directory/'provenance.json',json.dumps(provenance,indent=2,ensure_ascii=False)+'\n')
    return directory


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run')
    parser.add_argument('--evaluation',type=Path,help='Select an existing matching automated evaluation JSON when ambiguous')
    args=parser.parse_args(argv)
    try:path=generate(args.run,evaluation=args.evaluation)
    except (OSError,ValueError,KeyError,TypeError) as exc:parser.error(f'Report generation stopped: {exc}')
    print(path)


if __name__=='__main__':main()
