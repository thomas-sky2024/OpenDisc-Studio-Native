#!/usr/bin/env python3
"""Exercise a relocated standalone bundle with no Homebrew/Python PATH dependency."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import wave


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    source = args.bundle.resolve()
    with tempfile.TemporaryDirectory(prefix='opendisc-relocation-') as folder:
        temp = Path(folder).resolve()
        copied = temp / source.name
        shutil.copytree(source, copied, symlinks=True)
        backend = copied / 'Contents/Resources/Backend' if copied.suffix == '.app' else copied
        paths = json.loads((backend / 'runtime.json').read_text())
        env = dict(os.environ, PATH='/usr/bin:/bin:/usr/sbin:/sbin', PYTHONPATH='', PYTHONDONTWRITEBYTECODE='1',
                   OPENDISC_BACKEND=str(backend), OPENBDAUTH_FAKE_BURNER='1', OPENDISC_CHROMIUM=str(backend / paths['chromium']))
        env.pop('PYTHONHOME', None); env.pop('OPENDISC_PYTHON', None)
        if 'udfread' in paths: env['OPENDISC_UDFREAD'] = str(backend / paths['udfread'])
        events = []
        def job(tool, *arguments, okay=True):
            command = [str(backend / paths['python']), str(backend / 'tools/native_job.py'), str(temp / 'group-ready'), str(backend / 'tools' / tool), *map(str, arguments)]
            result = subprocess.run(command, cwd=temp, env=env, text=True, capture_output=True, timeout=120)
            events.append(dict(tool=tool, arguments=list(map(str, arguments)), status=result.returncode, stdout=result.stdout[-10000:], stderr=result.stderr[-10000:]))
            args.report.parent.mkdir(parents=True, exist_ok=True); args.report.write_text(json.dumps(events, indent=2))
            if (result.returncode == 0) != okay: raise AssertionError(result.stdout + '\n' + result.stderr)
            return result
        job('runtime_diagnostics.py')
        empty = temp / 'empty.bdproj'; job('native_bridge.py', 'new-disc', empty, '--name', 'Empty', '--')
        inspected = job('native_bridge.py', 'inspect', empty); assert not json.loads(inspected.stdout)['films']
        ffmpeg = backend / 'tools/macos/ffmpeg'
        fractional = temp/'fractional.264'
        subprocess.run([str(ffmpeg),'-nostdin','-v','error','-f','lavfi','-i','color=s=1920x1080:r=24000/1001',
            '-frames:v','24','-c:v','libx264','-threads','2','-pix_fmt','yuv420p','-level:v','4.1',
            '-x264-params','force-cfr=0','-f','h264',str(fractional)],check=True,env=env,timeout=30)
        fractional_project=temp/'fractional.bdproj'
        job('native_bridge.py','new-disc',fractional_project,'--name','Fractional','--',fractional)
        fractional_film=json.loads(fractional_project.read_text())['films'][0]
        assert fractional_film['video_details']['fps_raw']=='48000/1001' and fractional_film['fps']==23.976
        good = temp / 'AVC-AC3.mp4'; bad = temp / 'AVC-AAC.mp4'
        subprocess.run([str(ffmpeg), '-nostdin', '-v', 'error', '-f', 'lavfi', '-i', 'color=s=1920x1080:r=24', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000', '-t', '1', '-c:v', 'libx264', '-threads', '2', '-pix_fmt', 'yuv420p', '-level:v', '4.1', '-c:a', 'ac3', str(good)], check=True, env=env, timeout=30)
        subprocess.run([str(ffmpeg), '-nostdin', '-v', 'error', '-i', str(good), '-c:v', 'copy', '-c:a', 'aac', str(bad)], check=True, env=env, timeout=30)
        digest = hashlib.sha256(good.read_bytes()).digest()
        project = temp / 'import.bdproj'; job('native_bridge.py', 'import-disc', project, '--name', 'Concert', '--', good)
        summary = json.loads(job('native_bridge.py', 'inspect', project).stdout); assert len(summary['films']) == 1 and summary['films'][0]['audio'] == 1
        job('native_bridge.py', 'import-disc', temp / 'rejected.bdproj', '--name', 'Rejected', '--', bad, okay=False)
        assert not (temp / 'rejected.bdproj').exists() and not list(temp.glob('rejected-Media-*'))
        assert hashlib.sha256(good.read_bytes()).digest() == digest
        markers = temp / 'timeline.edl'
        markers.write_text('001  001  V  C  01:00:00:12  01:00:00:13  01:00:00:12  01:00:00:13\n'
                           '|C:ResolveColorBlue |M:Chapter test |D:1\n')
        film = summary['films'][0]['id']
        settings = dict(path=str(markers), fps='24', start='01:00:00:00', mode='auto')
        preview = json.loads(job('native_bridge.py', 'preview-markers', project, film, json.dumps(settings)).stdout)
        row = preview['rows'][0]
        assert preview['durationKnown'] and row['eligible'] and row['time'] == '00:00:00.500'
        with_chapters = temp / 'with-chapters.bdproj'
        job('native_bridge.py', 'edit', project, with_chapters, 'import-markers', film,
            json.dumps(dict(settings, digest=preview['digest'], selected=[row['id']])))
        srt = temp / 'Vietnamese.srt'
        srt.write_text('1\n00:00:00,100 --> 00:00:00,700\nPhụ đề tiếng Việt\n', encoding='utf-8')
        attached = temp / 'attached.bdproj'
        job('native_bridge.py', 'edit', with_chapters, attached, 'subtitle', film, srt, '--lang', 'vie')
        subtitle = json.loads(job('native_bridge.py', 'inspect', attached).stdout)['films'][0]['subtitleItems'][0]['id']
        request = dict(id=subtitle, cue=0, style=dict(shadow_size=2, offset_ms=50))
        rendered = json.loads(job('native_bridge.py', 'preview-subtitle', attached, film, json.dumps(request)).stdout)
        assert abs(rendered['cues'][0]['start'] - 0.15) < 1e-6 and rendered['image']
        styled = temp / 'styled.bdproj'
        job('native_bridge.py', 'edit', attached, styled, 'subtitle-style', film,
            json.dumps(dict(id=subtitle, style=rendered['style'], digest=rendered['digest'])))
        with_chapters = styled
        visual = json.loads(job('native_bridge.py', 'visual-seed', styled, 'cards').stdout)
        catalog=json.loads(job('native_bridge.py','visual-targets',styled).stdout)
        assert catalog == visual['targets'] and any(row['id']==f'title:{film}' for row in catalog)
        visual['document']['node_positions'] = {'menu:main': [128, 256]}
        visual['document']['pages'][0]['elements'][0].update(font_family='Liberation Sans', font_weight=700, italic=True)
        request_file = temp / 'visual-request.json'; request_file.write_text(json.dumps(visual['document']))
        visual_source = temp / 'VisualSource'
        job('native_bridge.py', 'visual-save', styled, visual_source, '@' + str(request_file))
        reopened = json.loads(job('native_bridge.py', 'visual-load', styled, visual_source).stdout)
        assert reopened['document']['format'] == 'opendisc-script-design'
        assert reopened['document']['node_positions'] == {'menu:main': [128, 256]}
        assert reopened['document']['pages'][0]['elements'][0]['font_family'] == 'Liberation Sans'
        assert (visual_source / 'assets/LICENSE-LiberationSans.txt').is_file()
        # A newly imported title must not prevent reopening the authored menu.
        added_project = temp / 'added-title.bdproj'
        changed = json.loads(styled.read_text())
        added = dict(changed['films'][0], id='added-film', name='Added film', is_main=False)
        changed['films'].append(added)
        added_project.write_text(json.dumps(changed))
        changed_session = json.loads(job('native_bridge.py','visual-load',added_project,visual_source).stdout)
        assert changed_session['document'] == reopened['document']
        assert any(t['id']=='title:added-film' for t in changed_session['targets'])
        changed_session['document']['order'].append('added-film')
        added_request = temp / 'added-visual.json';added_request.write_text(json.dumps(changed_session['document']))
        added_source = temp / 'AddedVisualSource'
        job('native_bridge.py','visual-save',added_project,added_source,'@'+str(added_request))
        assert json.loads((added_source/'visual-design.json').read_text())['order'][-1]=='added-film'
        visual_output = temp / 'VisualCompiled'
        job('script_menu.py', 'build', visual_source, styled, visual_output, '--simulate')
        simulation = json.loads((visual_output / 'report.json').read_text())['simulation']
        assert simulation['max_states'] == 8000000 and simulation['ok'] and not simulation['truncated']
        visual_master = job('master_disc.py', 'export', '--project', visual_output / 'compiled.bdproj', '--out', temp / 'visualmasters', '--label', 'VISUAL', '--format', 'package', '--capacity', 'BD-25', '--allow-warnings').stdout.strip().splitlines()[-1]
        job('master_disc.py', 'verify', visual_master)
        assert list(Path(visual_master).glob('*.iso'))
        menu = temp / 'Menu'; output = temp / 'Compiled'
        job('script_menu.py', 'init', menu, '--template', 'minimal', '--popup')
        job('script_menu.py', 'build', menu, with_chapters, output, '--simulate')
        interlaced_project = temp / 'interlaced-popup.bdproj'
        interlaced = json.loads(with_chapters.read_text())
        interlaced['films'][0]['fps'] = 29.97
        interlaced['films'][0]['video_details'].update(fps=29.97, fps_raw='60000/1001', is_interlaced=True, field_order='tt')
        interlaced_project.write_text(json.dumps(interlaced))
        interlaced_output = temp / 'InterlacedPopupCompiled'
        job('script_menu.py','build',menu,interlaced_project,interlaced_output,'--simulate')
        interlaced_report = json.loads((interlaced_output/'report.json').read_text())
        assert interlaced_report['simulation']['ok'] and not interlaced_report['simulation']['truncated']
        assert interlaced_report['popup_titles']==[film]
        model = json.loads((output / 'menu-model.json').read_text())
        page = next(page for page in model['pages'] if page['id'] == 'chapters')
        assert any(button['label'] == 'Chapter test' and button['action'].startswith(f'chapter:{film}:')
                   for button in page['buttons'])
        job('script_menu.py', 'test', output / 'compiled.bdproj')
        job('script_menu.py', 'verify', output)
        bluray = job('master_disc.py', 'export', '--project', output / 'compiled.bdproj', '--out', temp / 'bdmasters', '--label', 'CONCERT', '--format', 'package', '--capacity', 'BD-25', '--allow-warnings').stdout.strip().splitlines()[-1]
        job('master_disc.py', 'verify', bluray)
        assert (Path(bluray) / 'Disc-Structure/BDMV/index.bdmv').is_file()
        assert list(Path(bluray).glob('*.iso'))
        if 'udfread' in paths: assert json.loads((Path(bluray) / 'Reports/manifest.json').read_text())['checks']['readback']['status'] == 'PASS'
        assert hashlib.sha256(good.read_bytes()).digest() == digest
        data = temp / 'data'; data.mkdir(); (data / 'hello.txt').write_text('OpenDisc standalone mastering')
        master = job('master_disc.py', 'export', '--data', data, '--out', temp / 'masters', '--label', 'STANDALONE', '--format', 'iso', '--capacity', 'BD-25').stdout.strip().splitlines()[-1]
        job('master_disc.py', 'verify', master)
        report = json.loads((Path(master) / 'Reports/manifest.json').read_text())
        if 'udfread' in paths: assert report['checks']['readback']['status'] == 'PASS'
        pcm = temp / 'source.wav'
        with wave.open(str(pcm), 'wb') as out:
            out.setparams((2, 2, 44100, 300*588, 'NONE', 'not compressed')); out.writeframes(b'\x01\x00\xff\xff' * 300*588)
        cd = temp / 'album.cdproj'; job('native_bridge.py', 'new-cd', cd, '--name', 'Album', '--', pcm)
        cdmaster = job('audio_cd_master.py', 'export', cd, temp / 'cdmasters', '--format', 'both').stdout.strip().splitlines()[-1]
        job('audio_cd_master.py', 'verify', cdmaster)
        if copied.suffix == '.app': subprocess.run(['codesign', '--verify', '--deep', '--strict', str(copied)], check=True)
        assert not list(backend.rglob('__pycache__')), 'Backend mutated the signed bundle with bytecode caches'
        print(f'PASS: {len(events)} standalone CLI workflows in relocated {source.name}')


if __name__ == '__main__': main()
