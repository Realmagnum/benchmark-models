import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ab_tundra import compare
from campaign import recipe
from canary_quality import NEEDLES, score_needles, tail_cycle
from gates import check_path, path_gate, quality, routing
from parity import spill_diff
from integration import PARITY_MODES, next_action, parity_comparison
from radar import observe
from regression import verdict


class EvidenceTests(unittest.TestCase):
    def test_exact1_isolation_after_default_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            profile = folder / 'profile.json'
            profile.write_text('{"args": []}')
            cfg = {'base': 'new', 'profile': str(profile), 'patches': []}
            for name in ('cpu-iq', 'cpu-iq-fixed', 'pool'):
                spec = recipe({'id': 'probe', 'recipe': name}, cfg, folder, profile, 2)
                env = [spec['arms'][k]['env']['STRATA_CPU_IQ_ALL_EXACT1'] for k in 'AB']
                self.assertEqual(env, ['0', '0' if name == 'pool' else '1'])
                self.assertEqual('--pcie-frac' in spec['profile_overrides']['args_append'], name == 'cpu-iq-fixed')

    def test_equal_failures_are_still_blocking(self):
        def result(exe):
            return {k: dict(exe_sha256=exe, env=env, args=['--pf', '0,2,3,4,5,6'],
                            gpu={'gpu': 'Ada', 'driver': '610.88'}, passed=k in ('b6', 'unpadded'),
                            rc=int(k in ('unset', 'off')), log_sha256='same') for k, env in PARITY_MODES.items()}
        old, new = result('A'), result('B')
        report = parity_comparison(old, new)
        self.assertTrue(all(report['matches_reference'].values()))
        self.assertFalse(report['passed'])
        new['off']['log_sha256'] = 'different failures, same count'
        self.assertFalse(parity_comparison(old, new)['matches_reference']['off'])
        new['off']['exe_sha256'] = 'replacement'
        with self.assertRaises(ValueError):
            parity_comparison(old, new)

    def test_radar_replay_and_input_failure_do_not_erase_history(self):
        cfg = {'base': 'old', 'topics': {'54': ['EXP-024']},
               'jobs': [{'id': 'EXP-024', 'status': 'BLOCKED'}]}
        impact = {'base': 'old', 'head': 'new', 'files': 0, 'watch': {}, 'patches': {}, 'other_engine_paths': []}
        with tempfile.TemporaryDirectory() as tmp, patch('radar.STATE', Path(tmp)), patch('radar.inspect') as scan:
            scan.return_value = impact
            old = {'54': {'merged': None, 'comments': 0}}
            new = {'54': {'merged': None, 'comments': 1}}
            observe(None, cfg, 'new', old, 'Monday')
            self.assertEqual(observe(None, cfg, 'new', new, 'Tuesday')['updates'], ['54'])
            repeated = observe(None, cfg, 'new', new, 'Wednesday')
            self.assertFalse(repeated['changed'])
            self.assertEqual(repeated['pending'], ['54'])
            latest = Path(tmp) / 'latest.json'
            saved = latest.read_bytes()
            row, = json.loads(saved)['queue']
            self.assertEqual((row['verdict'], row['freshness']), ('BLOCKED', 'CHECK_BLOCKER'))
            scan.side_effect = RuntimeError('fetch failed')
            with self.assertRaises(RuntimeError):
                observe(None, cfg, 'new', old, 'Thursday')
            self.assertEqual(saved, latest.read_bytes())

    def test_failed_release_parity_stops_before_abba(self):
        with tempfile.TemporaryDirectory() as tmp, patch('integration.verified'):
            out = Path(tmp)
            for name in ('ada', 'ampere'):
                (out / f'{name}.json').write_text('{}')
            self.assertEqual(next_action(out, {}, {}, []), 'parity')
            (out / 'parity.json').write_text('{"passed": false}')
            self.assertEqual(next_action(out, {}, {}, []), 'BLOCKED_PARITY')

    def test_bisect_requires_reproducible_controls(self):
        runs = [dict(arm=k, startup={'ok': True}, active={'ok': True}, steps=[dict(step='sequence',
            quality=dict(passed=True, validated=True), prompt_per_s=40, decode_per_s=90, first_delta_s=1,
            total_s=10 if k == 'A' else 11, prompt_tokens=49, cached_tokens=0, payload_sha256='p',
            answer_sha16='answer', tool_calls_sha16='tools', finish_reason='stop')]) for k in 'ABBAABBA']
        self.assertEqual(verdict(runs, 'sequence'), 'bad')
        self.assertEqual(verdict(runs[:4], 'sequence'), 'skip')
        for r, elapsed in zip(runs, [10, 9.5, 10.7, 10, 10, 9.5, 10.7, 10]):
            r['steps'][0]['total_s'] = elapsed
        self.assertEqual(verdict(runs, 'sequence'), 'skip')
        for r in runs:
            r['steps'][0]['total_s'] = 10
        self.assertEqual(verdict(runs, 'sequence'), 'good')
        runs[3]['active']['ok'] = False
        self.assertEqual(verdict(runs, 'sequence'), 'skip')

    def test_direct_reads_are_not_cache_hits(self):
        text = ('decode expert cache hit rate: 100.0% (90 hits / 90 lookups); '
                '10 more read by the GPU over PCIe or from another GPU (10.0% of all 100 routed)')
        self.assertEqual(routing(text)['direct_pct'], 10.0)
        with self.assertRaises(ValueError):
            routing(text.replace('100 routed', '90 routed'))
        self.assertFalse(path_gate('', {'budgets': {'pool_workers': 6}}, {'budgets': {'pool_workers': 5}})['ok'])

    def test_fixed_share_requires_explicit_hybrid_execution(self):
        log = ('CpuMoeMissPool: active (workers=6, batch=0, pcie_frac=0.25, calib=off; explicit --pcie-frac)\n'
               'decode expert cache hit rate: 90.0% (81 hits / 90 lookups); '
               '10 more read by the GPU over PCIe (10.0% of all 100 routed)')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'engine.log'
            rules = {'fixed_pcie_frac': 0.25}
            path.write_text(log)
            self.assertTrue(check_path(path.parent, rules)['ok'])
            for bad in (log.replace('off;', 'on;'), log.replace('0.25', '0.20'), log.replace('81 hits', '90 hits'),
                        log + '\nCpuMoeMissPool: CPU pool takes 64 us/expert (CPU) -> pcie_frac 0.30'):
                path.write_text(bad)
                with self.assertRaisesRegex(ValueError, 'INVALID_TARGET_INACTIVE'):
                    check_path(path.parent, rules)

    def test_new_spill_keeps_symbol_identity_across_worktrees(self):
        def report(prefix, stores):
            return {'passed': not stores, 'entries': [{'tu': 'native_mmvq.cu', 'sm': 'sm_86',
                    'entry_function': f'_ZN_GLOBAL__N__{prefix}_14_native_mmvq_cu_02b5bc28kernel',
                    'spill_stores_bytes': stores, 'spill_loads_bytes': 0}]}
        delta = spill_diff(report('aaaaaaaa', 0), report('bbbbbbbb', 4))
        self.assertEqual(delta['new'], 1)
        self.assertFalse(delta['candidate_gate'])

    def test_long_period_and_truncation(self):
        unit = ''.join(chr(0x410 + i) for i in range(376))
        self.assertEqual(tail_cycle('prefix' + unit * 31 + unit[:19]), {'period_chars': 376, 'copies': 31})
        self.assertIsNone(tail_cycle(''.join(unit + str(i) for i in range(31))))
        truncated = quality({'answer': unit, 'finish_reason': 'length'}, {})
        self.assertFalse(truncated['passed'])
        self.assertIsNone(truncated['cycle'])
        self.assertFalse(quality({'answer': unit, 'finish_reason': 'length'}, {'finish': 'length'})['passed'])

    def test_strict_json(self):
        def passes(text):
            return quality({'answer': text, 'finish_reason': 'stop'}, {'json': 'records60'})['passed']
        sample = json.dumps([{'id': i, 'name': 'abc', 'score': 1.2} for i in range(1, 61)])
        self.assertTrue(passes(sample))
        self.assertFalse(passes(f'```json\n{sample}\n```'))
        self.assertFalse(passes(sample.replace('1.2', 'NaN')))
        self.assertFalse(passes(sample.replace('"id": 60', '"id": 59')))

    def test_activation_needs_evidence(self):
        rules = {'require': ['active'], 'reject': ['is off'], 'selected': [('dense', 'hc_q8')]}
        entry = {'area': 'dense', 'name': 'hc_q8', 'selected': True}
        manifest = {'paths': [entry]}
        self.assertTrue(path_gate('active', rules, manifest)['ok'])
        self.assertFalse(path_gate('active but is off', rules, manifest)['ok'])
        self.assertFalse(path_gate('active', rules)['ok'])
        entry['selected'] = False
        self.assertFalse(path_gate('active', rules, manifest)['ok'])

    def test_real_context_and_key_binding(self):
        expected = {key: value for key, value, _ in NEEDLES}
        answer = json.dumps(expected)
        def passes(text, count=131072, finish='stop'):
            return score_needles(text, count, 131072, finish)['recall_passed']
        self.assertTrue(passes(answer))
        wrapped = score_needles(f'```json\n{answer}\n```', 131072, 131072, 'stop')
        self.assertEqual(wrapped['recall_score'], '5/5')
        self.assertFalse(wrapped['strict_json'])
        self.assertFalse(wrapped['recall_passed'])
        self.assertFalse(passes(answer, 64000))
        self.assertFalse(passes(answer, finish='length'))
        self.assertFalse(passes('{"beta_port": 0,' + answer[1:]))
        expected['alpha_code'], expected['beta_port'] = expected['beta_port'], expected['alpha_code']
        self.assertFalse(passes(json.dumps(expected)))

    def test_faster_decode_can_be_slower_to_solution(self):
        runs = [{'arm': k, 'steps': [dict(step='test', quality=dict(passed=True, validated=True),
                prompt_per_s=40, decode_per_s=100 if k == 'A' else 130, first_delta_s=1,
                total_s=10 if k == 'A' else 12, prompt_tokens=900, cached_tokens=0,
                payload_sha256='p', answer_sha16='answer', tool_calls_sha16='tools', finish_reason='stop')]}
                for k in 'ABBAABBA']
        self.assertEqual(compare(runs)['test']['status'], 'KILL')
        self.assertEqual(compare(runs[:4])['test']['status'], 'INCONCLUSIVE')
        for r in runs:
            r['steps'][0]['total_s'] = 0.104 if r['arm'] == 'A' else 0.103
        self.assertEqual(compare(runs)['test']['status'], 'INCONCLUSIVE')
        for r in runs:
            r['steps'][0]['total_s'] = 0.104 if r['arm'] == 'A' else 0.101
        self.assertEqual(compare(runs)['test']['status'], 'KEEP')
        for r in runs:
            r['steps'][0]['cached_tokens'] = None
        self.assertEqual(compare(runs)['test']['status'], 'INVALID_INPUT')
        for r in runs:
            r['steps'][0]['cached_tokens'] = 0
        step = runs[1]['steps'][0]
        step['answer_sha16'] = 'other'
        self.assertEqual(compare(runs)['test']['status'], 'INCONCLUSIVE')
        step['cached_tokens'] = 512
        self.assertEqual(compare(runs)['test']['status'], 'INVALID_INPUT')
        step['quality']['passed'] = False
        self.assertNotIn('delta_B_vs_A', compare(runs)['test'])
