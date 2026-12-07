"""Fuse new explanation with original Safari video and authenticated local trace facts."""

import argparse
from hashlib import sha256
from pathlib import Path
import math
import subprocess
import tempfile

from PIL import Image

from uruha_web_log_codec import decode_conversation_log_line
from admissions_demo.combined_story import INTRO, LIVE
from admissions_demo.combined_visuals import intro_frame, strip, diagram
from admissions_demo.render_video import srt_time

FPS = 24
ARCHIVED_VIDEO = '2302049199ab1a4db3d76c39f6c8b2b65e80818e47c35a92a44c7e0b07261deb'
ROW_SHA = (
    'a98f903de3398bff63577e7f72c3517865423f367bfd3ccf42035bb86cf6d605',
    '06328cb64923370d4ecf487babd2225a2a9745b0f544eef6c86883b63a9a98f3',
    '7920cbb8a39ea2ece67fc86f65f00f0faae009d21144628df7e65b04265e5942',
    '0f4a4fe8f18a41e9c950c03d560b7955f22bee487deb6ca4c0c7382802a12a00',
    '2c63c484b0f3acf539a02fce13b78733fd36dd8721af801bddb7ae8afb355b50',
)


def require(condition, detail):
    if not condition:
        raise ValueError(f'Archived evidence mismatch: {detail}')


def evidence(log):
    original = log.read_bytes().splitlines(keepends=True)
    require(tuple(sha256(x).hexdigest() for x in original) == ROW_SHA, 'source rows')
    t1,t2,t3,t4,t5 = [decode_conversation_log_line(x)['cognition_trace']['runtime_trace'] for x in original]
    a = t1['desired_response_outcome_binding_p4']['current_binding']
    b = t2['desired_response_outcome_binding_p4']['previous_resolution']
    future = t1['runtime_temporal_graph_delivery_p4']['future']
    require(future['status']=='committed_outcome_locked' and future['outcome_accessed'] is False, 'outcome precommitment')
    require(a['prediction_id']==b['prediction_id'] and b['identity_bound'] and b['outcome']=='supported', 'linked support')
    update_nodes = {x.get('label'):x.get('payload') for x in t4['blackboard']}
    recall_nodes = {x.get('label'):x.get('payload') for x in t5['blackboard']}
    kind = 'multilingual_current_preference_p4'
    first = t3[kind]
    update = update_nodes[kind]
    recall = recall_nodes['typed_current_preference_recall_p4']
    require('preference_scope_canonicalization_p4' in update_nodes and 'utterance' in recall_nodes, 'actual graph nodes')
    require(first['current_memory_id']==update['previous_current_memory_id'] and update['history_preserved'], 'old record edge')
    require(recall['active_memory_id']==update['current_memory_id'] and recall['final_visible_surface_matches_contract']
            and not recall['historical_answer_use_count'], 'new record to visible answer')
    require(first['scope']==update['scope']==recall['scope']=='drink' and update['current_value']=='ルイボスティー'
            and first['current_value']=='熱可可', 'values and scope')
    return {'pred':a['prediction_id'],'old':first['current_memory_id'],'new':update['current_memory_id']}


def proc(args, *, capture=False):
    return subprocess.run(args,check=True,timeout=120,text=True,stdout=subprocess.PIPE if capture else None).stdout


def length_of(path):
    return float(proc(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)],capture=True).strip())


def build(raw, out_dir, lang, ev, avatar):
    voice, rate = ('Meijia','214') if not lang else ('Kyoko','215')
    base = 'UruhaBrain_解說與實際操作_繁中' if not lang else 'UruhaBrain_解説と実演_日本語'
    out = out_dir / (base + '.mp4')
    if out.exists() or out.with_suffix('.srt').exists():
        raise ValueError('Output exists; use another directory.')
    with tempfile.TemporaryDirectory(prefix='uruha-combined-') as directory:
        work=Path(directory)
        index=[]; subs=[]; stamps=[';FFMETADATA1']; position=0
        for i,cue in enumerate(INTRO+LIVE):
            phrase=work/f'{i}.txt'; phrase.write_text(cue.narration[lang],encoding='utf-8')
            sound=work/f'{i}.aiff'
            proc(['say','-v',voice,'-r',rate,'-f',str(phrase),'-o',str(sound)])
            speech=length_of(sound)
            native=(cue.bounds[1]-cue.bounds[0]) if cue.bounds else cue.length
            needed=max(native, speech/1.20+.48)
            n=math.ceil(needed*FPS)
            d=n/FPS
            pace=max(1.0,speech/(d-.42))
            visual=work/f'{i}-slide.png'
            panel=work/f'{i}-graph.png'
            if not cue.bounds:
                intro_frame(i,cue,lang,avatar).save(visual)
                inputs=['-loop','1','-i',str(visual),'-i',str(sound)]
                filters='[0:v]fps=24,setsar=1[view]'
                voice_map='1:a:0'
            else:
                start, end=cue.bounds
                strip(cue,lang).save(visual)
                inputs=['-ss',str(start),'-t',str(end-start),'-i',str(raw),'-i',str(sound),'-i',str(visual)]
                voice_map='1:a:0'
                tail=max(0,d-native+.05)
                if cue.graph and cue.graph!='end':
                    diagram(cue.graph,lang,ev).save(panel)
                    inputs+=['-i',str(panel)]
                    # Keep the original recording visible alongside an editorial
                    # view that follows only links present in the archived trace.
                    filters=(f'[0:v]fps=24,scale=1104:621,setsar=1,tpad=stop_mode=clone:stop_duration={tail:.6f},'
                             'pad=1920:1080:22:111:color=0x11172b[x];[x][3:v]overlay=1149:60[y];[y][2:v]overlay=0:912[view]')
                else:
                    filters=(f'[0:v]fps=24,scale=1600:900,setsar=1,tpad=stop_mode=clone:stop_duration={tail:.6f},'
                             'pad=1920:1080:160:6:color=0x11172b[x];[x][2:v]overlay=0:912[view]')
            segment=work/f'segment-{i:02d}.mp4'
            proc(['ffmpeg','-v','error',*inputs,'-filter_complex_threads','2','-filter_complex',filters,
                  '-map','[view]','-map',voice_map,'-af',f'atempo={pace:.8f},adelay=140,apad',
                  '-t',f'{d:.8f}','-c:v','libx264','-preset','veryfast','-crf','18','-pix_fmt','yuv420p',
                  '-c:a','aac','-ar','48000','-ac','1','-b:a','128k',str(segment)])
            index.append(f'file {segment.name}')
            subs.append(f'{i+1}\n{srt_time(position/FPS)} --> {srt_time((position+n)/FPS)}\n{cue.caption[lang]}\n')
            stamps+=['[CHAPTER]',f'TIMEBASE=1/{FPS}',f'START={position}',f'END={position+n}',f'title={cue.label[lang]}']
            print(f'{voice} {position/FPS:6.2f}s {cue.label[lang]} ({d:.2f}s)',flush=True)
            position+=n
        listing=work/'index.txt';listing.write_text('\n'.join(index)+'\n',encoding='utf-8')
        chapters=work/'chapters.txt';chapters.write_text('\n'.join(stamps)+'\n',encoding='utf-8')
        proc(['ffmpeg','-v','error','-f','concat','-safe','1','-i',str(listing),'-f','ffmetadata','-i',str(chapters),
              '-map','0:v','-map','0:a','-map_chapters','1','-c:v','copy','-c:a','aac','-b:a','128k',
              '-af','loudnorm=I=-16:TP=-1.5:LRA=8','-ar','48000','-metadata:s:a:0',f'language={"jpn" if lang else "zho"}',
              '-movflags','+faststart',str(out)])
        out.with_suffix('.srt').write_text('\n'.join(subs),encoding='utf-8')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',type=Path,required=True)
    p.add_argument('--trace',type=Path,required=True)
    p.add_argument('--avatar',type=Path)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--lang',choices=('zh','ja','both'),default='both')
    args=p.parse_args()
    require(sha256(args.raw.read_bytes()).hexdigest()==ARCHIVED_VIDEO,'video source')
    ev=evidence(args.trace)
    avatar=None
    if args.avatar:
        with Image.open(args.avatar) as src:
            avatar=src.convert('RGBA');avatar=avatar.crop(avatar.getbbox(alpha_only=True))
    args.output_dir.mkdir(mode=0o700,parents=True,exist_ok=True)
    for lang in (0,1) if args.lang=='both' else (int(args.lang=='ja'),):
        build(args.raw.resolve(), args.output_dir.resolve(), lang, ev, avatar)


if __name__=='__main__':
    main()
