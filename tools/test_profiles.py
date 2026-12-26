#!/usr/bin/env python3
"""Serial, tiered regression runner with explicit test lists (docs/TESTING.md).

Tiers (pick the smallest that covers the change):

  quick        reference checks after every rebuild: compiled ABI/catalog
               reference, ABI gate and ROM/state basics (no SDCC, ~1 min)
  <area>       focused changed-area suites (abi, signals, scheduler, swap,
               storage, gbui, sdk): use while developing a slice
  integration  cross-subsystem suites for risky changes (scheduler +
               signals + swap + ABI + shell, both profiles)
  full         every tests/test_*.py module, explicitly enumerated below;
               only on major section boundaries, release/publication gates
               or cross-cutting changes (ABI, format, scheduler contract)

Rules the runner enforces:
  * one module at a time, as its own subprocess, with single-thread BLAS;
    no compiler concurrency;
  * every module is listed exactly once in FULL; a tests/test_*.py file
    missing from FULL (or a listed module missing on disk) is an error,
    never a silent skip;
  * a module needing SDCC fails the run if --sdcc is not given;
  * output goes to one log file per module (no pipes: the sandbox has a
    small process limit); durations and the last lines are recorded.

Long runs can be split: --progress FILE keeps finished modules (result and
duration) and --budget SECONDS starts no new module after that time; call
again to continue. --prepare first runs the artifact steps the full suite
relies on (ROM build, demo/full saves, QA saves).

Usage:
  python -m tools.test_profiles                      # quick
  python -m tools.test_profiles abi --sdcc PATH
  python -m tools.test_profiles full --sdcc PATH --prepare \\
      --progress P.json --budget 330 --record docs/benchmarks/X.json
  python -m tools.test_profiles --list [PROFILE]"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Modules whose first argument is the SDCC compiler path.
SDCC = {
    'test_043', 'test_abi_gate_native', 'test_abi_gate_pyboy', 'test_background', 'test_blocking',
    'test_console_readline', 'test_desk_panels_pyboy', 'test_extent_heap', 'test_five_resident', 'test_four', 'test_gbui_area_pyboy', 'test_gbui_pyboy',
    'test_graphics_pyboy', 'test_gsh', 'test_gsh_signals_pyboy', 'test_gsh_swap_pyboy', 'test_gui_pyboy', 'test_handoff', 'test_init',
    'test_inline_publish', 'test_input_events_pyboy', 'test_key_char', 'test_lifecycle', 'test_ls_columns_pyboy', 'test_m2e_scheduler',
    'test_memory_inventory', 'test_pg_pyboy', 'test_pg_stdin_pyboy', 'test_preemption', 'test_proc_ps_max', 'test_processes', 'test_reboot_confirm_pyboy', 'test_relocation',
    'test_resources', 'test_rombank', 'test_scheduler', 'test_sdcc_bridge', 'test_sdcc_fs',
    'test_sdcc_hlcheck', 'test_sdcc_real', 'test_sdcc_runtime', 'test_segmented_runtime',
    'test_signals_native', 'test_spawn', 'test_startup_args', 'test_streams', 'test_supervision',
    'test_swap', 'test_swap_auto', 'test_swap_faults', 'test_virtualfs',
}

# Every regression module, in run order. Keep in step with tests/.
FULL = [
    'test_043', 'test_abi_gate', 'test_abi_gate_native', 'test_abi_gate_pyboy', 'test_background',
    'test_banked', 'test_bankhooks', 'test_blocking', 'test_blockredo', 'test_blockredo_pyboy', 'test_c',
    'test_cbank', 'test_chains', 'test_compact', 'test_console_readline', 'test_content_area_pyboy', 'test_console_service',
    'test_console_session', 'test_console_session_pyboy', 'test_contract_gsh', 'test_coverredo', 'test_coverredo_pyboy',
    'test_covers', 'test_dense', 'test_desk_controls_pyboy', 'test_desk_edit_pyboy', 'test_desk_notes_pyboy', 'test_desk_paint_pyboy', 'test_desk_panels_pyboy', 'test_durability', 'test_editor', 'test_editor_pyboy',
    'test_eight_resident_pyboy', 'test_extent_heap', 'test_extents', 'test_factory_recovery',
    'test_files_newpic_pyboy', 'test_files_notes_pyboy', 'test_files_paint_pyboy', 'test_files_save_pyboy', 'test_five_resident', 'test_format', 'test_four', 'test_gbtop_pyboy', 'test_gbui_area_pyboy', 'test_gbui_copy_fail_pyboy',
    'test_gbui_pyboy', 'test_graphics', 'test_graphics_pyboy', 'test_gsh', 'test_gsh_cat_pyboy', 'test_gsh_pyboy',
    'test_gsh_signals_pyboy', 'test_gsh_started_pyboy', 'test_gsh_swap_pyboy', 'test_gsh_title_pyboy', 'test_gui_pyboy', 'test_handoff', 'test_history', 'test_hwtest', 'test_init',
    'test_init_pyboy', 'test_inline_atomic', 'test_inline_publish', 'test_input_events',
    'test_input_events_pyboy', 'test_ir_redo', 'test_key_char', 'test_libc043', 'test_lifecycle', 'test_lookup', 'test_ls_columns_pyboy',
    'test_m2e_interrupt_pyboy', 'test_m2e_scheduler', 'test_maintenance', 'test_memory_inventory',
    'test_native', 'test_nine_resident_pyboy', 'test_notes_pyboy', 'test_open_flags_pyboy', 'test_overlay_foundation', 'test_overlay_lifecycle',
    'test_overlay_lifecycle_pyboy', 'test_overlay_pyboy', 'test_paint_storage', 'test_palette_tokens_pyboy', 'test_pg_pyboy', 'test_pg_stdin_pyboy', 'test_pinned_contexts',
    'test_power_pyboy', 'test_preemption', 'test_preemption_pyboy', 'test_proc_ps_max', 'test_processes', 'test_pyboy',
    'test_qualification', 'test_reboot_confirm_pyboy', 'test_recovery_native', 'test_recovery_native_pyboy', 'test_relax',
    'test_relocation', 'test_replace', 'test_replace_pyboy', 'test_resources', 'test_rombank',
    'test_romfs', 'test_save_tool', 'test_scheduler', 'test_scheduler_pyboy', 'test_sdcc_bridge',
    'test_sdcc_fs', 'test_sdcc_hlcheck', 'test_sdcc_real', 'test_sdcc_runtime', 'test_segmented_format',
    'test_segmented_runtime', 'test_services', 'test_services_pyboy', 'test_signals', 'test_signals_native',
    'test_slice', 'test_splash', 'test_splash_navy_pyboy', 'test_splash_pyboy', 'test_spawn', 'test_sram32', 'test_sram_capacity', 'test_sram_probe', 'test_stack',
    'test_stack_pyboy', 'test_startup_args', 'test_startup_args_pyboy', 'test_state', 'test_stdio',
    'test_storage_v9', 'test_storcheck', 'test_streams', 'test_streams_pyboy', 'test_supervision',
    'test_swap', 'test_swap_auto', 'test_swap_auto_direct', 'test_swap_faults', 'test_swap_lease_release',
    'test_swap_pyboy', 'test_swap_storage', 'test_terminal', 'test_virtualfs',
]

TOOLS = {'verify_reference': ['-m', 'tools.verify_reference']}

PROFILES = {
    'quick': ['verify_reference', 'test_abi_gate', 'test_state', 'test_compact'],
    'abi': ['verify_reference', 'test_abi_gate', 'test_abi_gate_native', 'test_abi_gate_pyboy', 'test_signals',
            'test_signals_native', 'test_services', 'test_startup_args', 'test_sdcc_bridge', 'test_compact',
            'test_segmented_format', 'test_overlay_foundation', 'test_memory_inventory', 'test_preemption'],
    'signals': ['test_signals', 'test_signals_native', 'test_abi_gate', 'test_abi_gate_native', 'test_m2e_scheduler',
                'test_m2e_interrupt_pyboy', 'test_gsh_signals_pyboy'],
    # Contract parity rows (docs/contract/CONTRACT.md C-030d) on the GBC.
    'contract': ['test_contract_gsh', 'test_gsh', 'test_gsh_pyboy', 'test_gsh_cat_pyboy', 'test_gsh_signals_pyboy',
                 'test_gsh_title_pyboy', 'test_editor', 'test_console_readline'],
    # C-052 G-Shell title follows cd, plus the shell suites whose built-in
    # error paths were compacted in the same step.
    'title': ['test_gsh_title_pyboy', 'test_gsh', 'test_gsh_pyboy', 'test_contract_gsh', 'test_gsh_cat_pyboy',
              'test_console_readline', 'test_gsh_signals_pyboy'],
    # C-017f "N started" in one console write, and the number printer that
    # jobs, status and the exit reports now share.
    'jobs': ['test_gsh_started_pyboy', 'test_gsh', 'test_gsh_pyboy', 'test_contract_gsh', 'test_gsh_signals_pyboy',
             'test_gsh_swap_pyboy', 'test_streams_pyboy', 'test_power_pyboy'],
    # C-041 G-Shell cat: whole file, recovery fallback, streams through cat.
    'cat': ['test_gsh_cat_pyboy', 'test_gsh', 'test_contract_gsh', 'test_streams_pyboy', 'test_startup_args_pyboy',
            'test_factory_recovery', 'test_console_session_pyboy'],
    # C-053 ls in columns: layout at 20 and 80, ls -l / redirect bytes, no
    # G-Shell built-in, plus every suite that lists folders or pipes ls.
    'ls': ['test_ls_columns_pyboy', 'test_gsh', 'test_gsh_pyboy', 'test_contract_gsh', 'test_streams',
           'test_streams_pyboy', 'test_overlay_pyboy', 'test_gsh_cat_pyboy', 'test_gsh_title_pyboy',
           'test_memory_inventory'],
    # C-054 shared pager pg (the 67th factory program): paging keys, screen
    # model, a second console size, plus the catalog-count and factory-ID
    # suites that a new factory program touches. C-054b: stdin, pipes,
    # several files and typed keys (test_pg_stdin_pyboy), and the streams.
    'pg': ['test_pg_pyboy', 'test_pg_stdin_pyboy', 'test_streams_pyboy', 'verify_reference', 'test_compact', 'test_durability', 'test_overlay_lifecycle',
           'test_memory_inventory', 'test_gsh', 'test_gsh_cat_pyboy', 'test_ls_columns_pyboy', 'test_editor_pyboy'],
    # C-055 shared reboot and shutdown (the 68th and 69th factory programs):
    # confirmation, supervised restart, the safe message and hold, plus the
    # catalog-count and factory-ID suites, init restart and recovery reboot.
    # test_reboot_confirm_pyboy builds reboot.c with the PC's constant too.
    'power': ['test_power_pyboy', 'test_reboot_confirm_pyboy', 'verify_reference', 'test_compact', 'test_durability', 'test_overlay_lifecycle',
              'test_memory_inventory', 'test_pg_pyboy', 'test_init_pyboy', 'test_recovery_native_pyboy',
              'test_preemption_pyboy'],
    'supervision': ['test_gsh','test_gsh_pyboy', 'test_contract_gsh', 'test_gsh_cat_pyboy','test_gsh_signals_pyboy', 'test_gbtop_pyboy', 'test_gsh_swap_pyboy',
                    'test_supervision', 'test_swap_pyboy', 'test_signals', 'test_signals_native'],
    'scheduler': ['test_scheduler', 'test_scheduler_pyboy', 'test_preemption', 'test_preemption_pyboy',
                  'test_m2e_scheduler', 'test_pinned_contexts', 'test_blocking', 'test_lifecycle', 'test_stack'],
    'swap': ['test_swap', 'test_swap_auto', 'test_swap_auto_direct', 'test_swap_faults', 'test_swap_lease_release',
             'test_swap_storage', 'test_swap_pyboy', 'test_gsh_swap_pyboy'],
    'storage': ['test_durability', 'test_replace', 'test_blockredo', 'test_chains', 'test_overlay_lifecycle',
                'test_overlay_foundation', 'test_covers', 'test_storage_v9', 'test_sram32', 'test_sram_capacity'],
    'gbui': ['test_gbui_pyboy', 'test_gbui_copy_fail_pyboy', 'test_gui_pyboy', 'test_graphics',
             'test_graphics_pyboy', 'test_input_events', 'test_input_events_pyboy', 'test_editor_pyboy',
             'test_desk_edit_pyboy', 'test_desk_notes_pyboy', 'test_files_save_pyboy',
             'test_desk_controls_pyboy', 'test_desk_paint_pyboy', 'test_files_paint_pyboy',
             'test_files_newpic_pyboy', 'test_notes_pyboy', 'test_files_notes_pyboy', 'test_key_char',
             'test_palette_tokens_pyboy', 'test_content_area_pyboy', 'test_gbui_area_pyboy', 'test_desk_panels_pyboy'],
    # C-051 content area query (C-043 item 4): gfx_area, the pointer clamp
    # and centre, Desk hit-box edges, GBUI and Desk geometry at two area
    # sizes, Desk's page counter, plus the pointer-driven GUI suites.
    'area': ['test_content_area_pyboy', 'test_gbui_area_pyboy', 'test_desk_panels_pyboy', 'test_graphics_pyboy', 'test_desk_controls_pyboy', 'test_gbui_pyboy',
             'test_gui_pyboy', 'test_input_events_pyboy', 'test_palette_tokens_pyboy'],
    # C-043 palette tokens: token roles and Desk attributes, plus the GUI
    # round trips whose screens now draw through the tokens.
    'tokens': ['test_palette_tokens_pyboy', 'test_desk_controls_pyboy', 'test_desk_paint_pyboy',
               'test_desk_notes_pyboy', 'test_files_paint_pyboy', 'test_files_newpic_pyboy',
               'test_gbui_pyboy', 'test_gbui_copy_fail_pyboy', 'test_graphics_pyboy', 'test_splash_pyboy',
               'test_splash_navy_pyboy'],
    # Splash in mountain navy (owner 2026-12-23): pinned colours, ROM bytes
    # and PyBoy palette RAM, plus the splash behaviour suites.
    'splash': ['test_splash_navy_pyboy', 'test_splash', 'test_splash_pyboy'],
    # C-012 / C-042 keyboard first: gb_key_char stub and gbui_text_type, plus
    # every text-entry suite unchanged with no keyboard present.
    'keyboard': ['test_key_char', 'test_notes_pyboy', 'test_files_notes_pyboy', 'test_desk_notes_pyboy',
                 'test_editor', 'test_editor_pyboy', 'test_desk_edit_pyboy', 'test_gbui_pyboy',
                 'test_input_events', 'test_input_events_pyboy', 'test_console_readline'],
    # C-019c host-C open flags and the C-002 portable fixes in ports/: every
    # suite that runs a program linked with c_sdk/runtime.c or an SDCC twin.
    'hostc': ['test_open_flags_pyboy', 'verify_reference', 'test_c', 'test_stdio', 'test_043', 'test_cbank',
              'test_format', 'test_libc043', 'test_compact', 'test_sdcc_fs', 'test_relocation'],
    'install': ['test_overlay_foundation', 'test_overlay_pyboy', 'test_overlay_lifecycle', 'test_memory_inventory',
                'test_factory_recovery'],
    'sdk': ['test_sdcc_bridge', 'test_sdcc_runtime', 'test_sdcc_real', 'test_sdcc_hlcheck', 'test_relocation',
            'test_segmented_format', 'test_segmented_runtime', 'test_memory_inventory', 'test_c', 'test_libc043'],
}
PROFILES['integration'] = list(dict.fromkeys(
    PROFILES['abi'] + PROFILES['signals'] + PROFILES['scheduler'] + PROFILES['swap'] +
    ['test_gsh', 'test_gsh_pyboy', 'test_gsh_cat_pyboy', 'test_gsh_started_pyboy', 'test_gsh_title_pyboy', 'test_ls_columns_pyboy', 'test_pg_pyboy', 'test_pg_stdin_pyboy', 'test_power_pyboy', 'test_contract_gsh', 'test_gsh_signals_pyboy', 'test_supervision', 'test_gbtop_pyboy', 'test_init_pyboy',
     'test_recovery_native_pyboy', 'test_splash', 'test_splash_navy_pyboy', 'test_splash_pyboy', 'test_stack_pyboy', 'test_qualification']))
PROFILES['full'] = FULL

PREPARE = [['build.py'], ['-m', 'tools.make_demo_save'], ['-m', 'tools.make_demo_save', '--full'],
           ['-m', 'tools.qualify', '--build']]


def check_lists():
    on_disk = sorted(p.stem for p in (ROOT / 'tests').glob('test_*.py'))
    missing, extra = sorted(set(on_disk) - set(FULL)), sorted(set(FULL) - set(on_disk))
    dup = sorted({m for m in FULL if FULL.count(m) > 1})
    unknown = sorted({m for p in PROFILES.values() for m in p} - set(FULL) - set(TOOLS))
    errors = []
    if missing:
        errors.append('tests not listed in FULL (would be skipped): ' + ', '.join(missing))
    if extra:
        errors.append('FULL lists modules not on disk: ' + ', '.join(extra))
    if dup:
        errors.append('duplicates in FULL: ' + ', '.join(dup))
    if unknown:
        errors.append('profiles name unknown modules: ' + ', '.join(unknown))
    if SDCC - set(FULL):
        errors.append('SDCC set names unknown modules: ' + ', '.join(sorted(SDCC - set(FULL))))
    if errors:
        raise SystemExit('\n'.join(errors))


def env():
    e = dict(os.environ)
    e.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONPATH=str(ROOT))
    return e


def command(module, sdcc):
    if module in TOOLS:
        return [sys.executable] + TOOLS[module]
    args = [sys.executable, '-m', 'tests.' + module]
    if module in SDCC:
        if not sdcc:
            raise SystemExit('%s needs --sdcc (refusing to skip it)' % module)
        args.append(sdcc)
    return args


def run_one(args, log):
    t = time.time()
    with open(log, 'w') as f:
        rc = subprocess.call(args, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=env())
    tail = [l for l in Path(log).read_text(errors='replace').splitlines() if l.strip()][-3:]
    return rc, round(time.time() - t, 2), tail


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('profiles', nargs='*', default=['quick'])
    p.add_argument('--sdcc')
    p.add_argument('--list', action='store_true')
    p.add_argument('--prepare', action='store_true')
    p.add_argument('--progress', type=Path)
    p.add_argument('--budget', type=float, default=1e9)
    p.add_argument('--record', type=Path)
    p.add_argument('--logs', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'gbunix-test-logs')
    a = p.parse_args()
    check_lists()
    for name in a.profiles:
        if name not in PROFILES:
            raise SystemExit('unknown profile %s (have: %s)' % (name, ', '.join(PROFILES)))
    modules = list(dict.fromkeys(m for n in a.profiles for m in PROFILES[n]))
    if a.list:
        for m in modules:
            print(m + (' [sdcc]' if m in SDCC else ''))
        return 0
    for m in modules:
        command(m, a.sdcc)          # refuse early, before anything runs
    a.logs.mkdir(parents=True, exist_ok=True)
    state = json.loads(a.progress.read_text()) if a.progress and a.progress.exists() else {}
    results = state.setdefault('results', {})
    state.setdefault('profiles', a.profiles)
    if a.prepare and not state.get('prepared'):
        for step in PREPARE:
            rc, sec, tail = run_one([sys.executable] + step, a.logs / ('prepare-%s.log' % '_'.join(s.strip('-').replace('.', '_') for s in step)))
            print('prepare', ' '.join(step), 'rc', rc, sec, 's', flush=True)
            if rc:
                raise SystemExit('prepare step failed: %s' % ' '.join(step))
        state['prepared'] = True
    start = time.time()
    for m in modules:
        if m in results and results[m]['rc'] == 0:
            continue
        if time.time() - start > a.budget:
            print('budget reached; run again to continue', flush=True)
            break
        rc, sec, tail = run_one(command(m, a.sdcc), a.logs / (m + '.log'))
        results[m] = {'rc': rc, 'seconds': sec, 'tail': tail}
        print('%-32s %s %8.2f s' % (m, 'PASS' if rc == 0 else 'FAIL rc=%d' % rc, sec), flush=True)
        if a.progress:
            a.progress.write_text(json.dumps(state, indent=1))
    done = [m for m in modules if m in results]
    failed = [m for m in done if results[m]['rc']]
    print('%d/%d run, %d failed%s; %.1f min recorded' % (
        len(done), len(modules), len(failed), (': ' + ', '.join(failed)) if failed else '',
        sum(results[m]['seconds'] for m in done) / 60))
    if a.record and len(done) == len(modules):
        a.record.write_text(json.dumps({'profiles': a.profiles, 'modules': len(modules),
                                        'passed': len(done) - len(failed),
                                        'minutes': round(sum(results[m]['seconds'] for m in done) / 60, 1),
                                        'results': {m: results[m] for m in modules}}, indent=2) + '\n')
    return 1 if failed or len(done) < len(modules) else 0


if __name__ == '__main__':
    sys.exit(main())
