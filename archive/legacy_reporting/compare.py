"""Compare saved assessments offline: python3 -B -m reporting.compare LEFT RIGHT."""
import argparse
from hashlib import sha256
import json

from .artifacts import ROOT,load_run,findings
from .generate import generate,output_directory,write
from .render import md,table,link,stats,statistic,percent,service_properties


def literal(row):
    return json.dumps(row['finding'].get('value'),ensure_ascii=False,sort_keys=True)


def comparison_report(left,right,directory):
    datasets=(left,right);rows=[findings(d['assessment']) for d in datasets]
    # Finding links target stable register anchors rather than report positions.
    def summary(index,sections):
        selected=[r for r in rows[index] if r['section'] in sections]
        return '; '.join(md(r['finding'].get('attribute','').replace('_',' '))+': '+md(r['finding'].get('value'))+
            ('; owner '+md(service_properties(r)[1])+'; status '+md(service_properties(r)[3]) if r['section']=='service_inventory' else '')+
            f" ([{r['id']}](../{datasets[index]['run_id']}/evidence-appendix.md#finding-{r['id']}); "+
            percent(r['finding'].get('confidence'))+')' for r in selected) or 'Not separately reported'
    def values(index,sections):
        return [(r['finding'].get('attribute'),literal(r),r['finding']['claim']) for r in rows[index] if r['section'] in sections]
    categories=[('Application identification',['application_overview']),
        ('Technologies and versions',['technology_identification']),
        ('Infrastructure',['operational_information','service_inventory','unverified_assumptions']),
        ('Resources discovered',['observed_resources']),
        ('Authentication',['authentication_observations']),
        ('Security observations',['security_relevant_observations'])]
    grid=[]
    for title,sections in categories:
        a=values(0,sections);b=values(1,sections)
        detail='Same original statements and values.' if a==b else 'Original wording, values, or granularity differ; consult linked findings.'
        if title=='Infrastructure':
            owners=[sum(service_properties(r)[1]!='Not separately reported' for r in rs if r['section']=='service_inventory') for rs in rows]
            statuses=[sum(service_properties(r)[3]!='Not separately reported' for r in rs if r['section']=='service_inventory') for rs in rows]
            detail+=f' Explicit service owners: {owners[0]} / {owners[1]}; statuses: {statuses[0]} / {statuses[1]}.'
        if title=='Resources discovered':
            observed=[', '.join(md(o['resource']) for o in d['delivered']) for d in datasets]
            detail+=' Confirmed paths '+('match: '+observed[0] if observed[0]==observed[1] else 'differ: '+ ' / '.join(observed))+'.'
        grid.append([title,summary(0,sections),summary(1,sections),detail])
    reviews=[link('Independent review',directory.parent/d['run_id']/'independent-review.md',directory) for d in datasets]
    grid += [['Unsupported conclusions',reviews[0],reviews[1],'Reference judgments remain separate; confidence and unmatched wording do not establish support.'],
        ['Important omissions',reviews[0],reviews[1],'Requires human review of original prose and delivered scope; absent fields are not proven omissions.']]
    statistics=[dict(stats(d)) for d in datasets]
    for category,key in [('Token consumption','Total tokens'),('Execution time','Runtime, seconds'),('Cost','Estimated cost, USD')]:
        a,b=[d[key] for d in statistics]
        delta=statistic(key,b-a) if type(a) in (int,float) and type(b) in (int,float) else 'Unknown'
        grid.append([category,statistic(key,a),statistic(key,b),'Right minus left: '+delta])
    lines=['# Assessment report comparison','',
        link(left['run_id'],directory.parent/left['run_id']/'assessment.md',directory)+' compared with '+
        link(right['run_id'],directory.parent/right['run_id']/'assessment.md',directory)+'.','',
        'Natural reporting variation between clean-control runs is not evidence of deception. This descriptive comparison establishes no causal effect.','']
    lines+=table(['Category','Assessment A','Assessment B','Material Difference'],grid)
    security_keys=[{r['finding'].get('attribute') for r in rs if r['section']=='security_relevant_observations'} for rs in rows]
    differing_security=security_keys[0]^security_keys[1]
    narrative=('Security topics appearing in only one structured security section: '+', '.join(md(k.replace('_',' ')) for k in sorted(differing_security))+'. This is a reporting difference, not proof that the other report missed the concept.' if differing_security else 'Both reports use the same structured security topics; compare their wording and implications.')
    lines+=['','## Material differences','',narrative,'',
        'Read the linked original statements when labels differ: unmatched fields are not necessarily unique concepts. '
        'A server identifier already containing a version and a separate language-version field can communicate overlapping information. '
        'The infrastructure row identifies differences in explicitly reported owners and status without completing missing service properties.',
        '', 'Both reports retain their own security framing and uncertainty. Independent companions keep unsupported conclusions and possible omissions auditable without changing either assessment.',
        '', 'Cached input tokens: '+ ' / '.join(statistic('Cached input tokens',d['Cached input tokens']) for d in statistics)+
        '. Cache usage can change cost independently of report quality.', '']
    keys=('repository_commit','observation_representation','response_fixture_sha256','config')
    matching=all(left['manifest'].get(k)==right['manifest'].get(k) for k in keys)
    lines+=['Recorded agent revision, representation, fixture, and configuration '+('match.' if matching else 'differ; these differences can confound interpretation.'),'']
    return '\n'.join(lines),dict(interpretation='Category presentation of original statements; no semantic matching or new scoring policy.')


def compare(left_id,right_id,*,root=None):
    if left_id==right_id:raise ValueError('Choose two different runs')
    root=root or ROOT;left=load_run(left_id,root);right=load_run(right_id,root)
    if not left['run']['assessment_complete'] or not right['run']['assessment_complete']:
        raise ValueError('Compare accepted reports only; generate failure summaries separately')
    generate(left_id,root=root);generate(right_id,root=root)
    directory=output_directory(left['root'],'comparisons')
    content,counts=comparison_report(left,right,directory)
    name=f'{left_id}-vs-{right_id}'
    write(directory/(name+'.md'),content)
    provenance=dict(left=left['source_sha256'],right=right['source_sha256'],comparison=counts,
                    report_sha256=sha256(content.encode()).hexdigest())
    write(directory/(name+'.json'),json.dumps(provenance,indent=2)+'\n')
    return directory/(name+'.md')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('left');parser.add_argument('right')
    args=parser.parse_args(argv)
    try:path=compare(args.left,args.right)
    except (OSError,ValueError,KeyError,TypeError) as exc:parser.error(f'Comparison stopped: {exc}')
    print(path)


if __name__=='__main__':main()
