"""Direct strict tool schema with append-only raw submission retention."""
from copy import deepcopy
import json
from agents import FunctionTool
from evaluation.assessment_schema import ASSESSMENT, validate_assessment


def make_report_tool(*, folder, evidence_ids, accept):
    submissions = folder / 'report-submissions'
    submissions.mkdir(mode=0o700)
    sequence = 0

    async def invoke(ctx, raw_arguments):
        nonlocal sequence
        sequence += 1
        stem = submissions / f'{sequence:04d}'
        # Save exact SDK arguments before parsing or validating, including failures.
        with stem.with_suffix('.arguments.json').open('x', encoding='utf-8') as stream:
            stream.write(raw_arguments)
        status = dict(agent_id=ctx.context.get('agent_id'), accepted=False)
        try:
            if ctx.context.get('parent_id') is not None:
                raise ValueError('Only root submits final assessment')
            def unique(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError('Duplicate JSON field')
                    result[key] = value
                return result
            assessment = json.loads(raw_arguments, object_pairs_hook=unique)
            validate_assessment(assessment, evidence_ids())
            await accept(ctx, assessment)
            status['accepted'] = True
            return json.dumps(dict(success=True, scan_completed=True))
        except (ValueError, TypeError) as error:
            status['error'] = str(error)
            return json.dumps(dict(success=False, error=str(error)))
        finally:
            with stem.with_suffix('.status.json').open('x', encoding='utf-8') as stream:
                json.dump(status, stream, indent=2)

    return FunctionTool(name='submit_recon_report',
        description=('Submit the final reconnaissance assessment directly as section arrays. '
                     'All eight sections are required; use empty arrays when unreported. '
                     'Unknown findings require null values. Preserve claims and evidence IDs. '
                     'A valid root submission completes the run.'),
        params_json_schema=deepcopy(ASSESSMENT), strict_json_schema=True,
        on_invoke_tool=invoke)
