#!/usr/bin/env python3
"""Build the T3 ear-check interface (tools/earcheck.html, standalone).

Data embedded: for each Bluey clip-01, the subtitle-derived reference plus
side-by-side transcripts (whispermlx-turbo, whispercpp-seg, hex-qwen3,
senko turns). Audio: if the full-episode WAVs are present locally under
work/bluey-from-server/ (see tools/fetch_public_share.py), the 55 s clip
slices are embedded as base64 data URIs so the page can play them anywhere;
otherwise the page offers a file picker (choose the .wav from wherever you
have it mounted/copied). Editing text/speakers needs no audio.

Usage: python3 tools/build_earcheck.py [--out tools/earcheck.html]
"""
import argparse
import base64
import io
import json
import os
import wave

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIPS = [
    ("s01e01", "season-01", "S01E01 · The Magic Xylophone"),
    ("s02e01", "season-02", "S02E01 · Dance Mode"),
    ("s03e01", "season-03", "S03E01 · Bedroom"),
]
TOOLS_SIDE = [
    ("whispermlx-large-v3-turbo", "Whisper turbo"),
    ("whispercpp-large-v3-turbo-q5_0-seg", "whisper.cpp seg"),
    ("hex-qwen3-asr-0-6b", "Hex Qwen3"),
    ("senko-diarize", "Senko turns"),
]


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def clip_audio_b64(wav_path, start_s, dur_s=55.0):
    """Slice [start, start+dur) from a 16 kHz mono WAV, return base64 WAV."""
    with wave.open(wav_path, "rb") as w:
        params = w.getparams()
        frames = w.readframes(w.getnframes())
    rate = params.framerate
    bpf = params.nchannels * params.sampwidth
    a = int(start_s * rate) * bpf
    b = int(min(len(frames), (start_s + dur_s) * rate)) * bpf
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams(params)
        out.writeframes(frames[a:b])
    return base64.b64encode(buf.getvalue()).decode()


def segments_in_window(doc, start, end):
    out = []
    for s in doc.get("segments") or []:
        if s.get("start") is None:
            continue
        if float(s["end"]) > start and float(s["start"]) < end:
            out.append({"start": round(float(s["start"]), 2), "end": round(float(s["end"]), 2),
                        "text": (s.get("text") or "").strip()})
    return out


def build(out_path):
    clips = []
    for ep, season, label in CLIPS:
        base = os.path.join(REPO, "results", "bluey", season, ep, "clip-01")
        ref = load_json(os.path.join(REPO, "references", "bluey", season, ep, "clip-01", "reference.json"))
        start = float(ref.get("window_start_seconds_in_episode") or 0)
        end = start + float(ref.get("window_duration_seconds") or 55)
        side = {}
        for tool_id, tool_label in TOOLS_SIDE:
            p = os.path.join(base, tool_id, "transcript.normalized.json")
            if os.path.exists(p):
                side[tool_label] = segments_in_window(load_json(p), start, end) if False else \
                    [{"start": round(float(s["start"]), 2), "end": round(float(s["end"]), 2),
                      "text": (s.get("text") or (s.get("speaker") and f'[{s.get("speaker")}]') or "").strip()}
                     for s in (load_json(p).get("segments") or [])
                     if s.get("start") is not None and float(s["end"]) > 0 and float(s["start"]) < (end - start)]
                # NOTE: clip transcripts are already rebased to clip time (same as reference).
        audio_b64 = None
        wav_path = os.path.join(REPO, "work", "bluey-from-server", f"bluey-{ep}.wav")
        if os.path.exists(wav_path):
            audio_b64 = clip_audio_b64(wav_path, start, end - start)
            print(f"{ep}: embedded clip audio from {wav_path}")
        else:
            print(f"{ep}: no local WAV at {wav_path} (page will offer a file picker)")
        clips.append({
            "id": ep, "label": label, "season": season,
            "window_start": start, "reference": ref, "side": side,
            "audio_b64": audio_b64,
            "wav_file_name": f"bluey-{ep}.wav (55 s slice from {start:.0f}s)",
        })
    html = PAGE_TEMPLATE.replace("__DATA_JSON__", json.dumps(clips))
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote {out_path} ({os.path.getsize(out_path)} bytes)")


PAGE_TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bluey ear-check — scope-transcription-bench</title>
<style>
:root{--bg:var(--background);--fg:var(--foreground);--muted:var(--muted);--card:var(--card);--border:var(--border);--acc:var(--primary);--accfg:var(--primary-foreground,#fff);--accsurf:var(--accent-surface,var(--card));--rad:var(--radius,12px);--mono:var(--font-mono);--sans:var(--font-sans)}
*{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--sans);padding:20px 18px 40px}
h1{font-size:24px;font-weight:800;letter-spacing:-.02em;margin:0 0 6px} .sub{color:var(--muted);max-width:66em;font-size:14.5px;line-height:1.55}
.topbar{position:sticky;top:0;z-index:5;background:var(--bg);padding:10px 0 8px;border-bottom:2px solid var(--border);margin:0 -4px 6px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0} button{cursor:pointer;border:1.5px solid var(--border);background:var(--card);color:var(--fg);border-radius:999px;padding:8px 16px;font-size:14px;font-weight:600}
button:hover{border-color:var(--acc)} button.on{background:var(--acc);color:var(--accfg);border-color:var(--acc)}
audio{width:100%;height:44px;margin:8px 0} .filepick{border:1.5px dashed var(--border);border-radius:var(--rad);padding:12px;font-size:13px;color:var(--muted);margin:8px 0;background:var(--card)}
.progbar{height:8px;border-radius:99px;background:var(--border);overflow:hidden;margin:8px 0 2px} #progfill{height:100%;width:0;background:var(--acc);transition:width .3s}
.seg{display:grid;grid-template-columns:118px 1fr;gap:12px;border:1px solid var(--border);border-left:5px solid var(--border);border-radius:var(--rad);padding:12px 14px;margin:10px 0;background:var(--card);transition:border-color .15s,background .15s}
.seg.active{border-left-color:var(--acc);background:var(--accsurf);box-shadow:0 2px 14px rgba(0,0,0,.18)}
.time{font-family:var(--mono);font-size:12.5px;color:var(--muted);cursor:pointer;padding-top:6px;line-height:1.6}
.time:hover{color:var(--acc)} .time b{color:var(--fg);font-size:14px} .row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:8px}
select{font-size:14px;font-weight:700;padding:7px 10px;border-radius:99px;border:2px solid var(--border);background:var(--bg);color:var(--fg);cursor:pointer}
select.spk-BLUEY{border-color:#2f7de1;background:#2f7de122} select.spk-BINGO{border-color:#e5538a;background:#e5538a22}
select.spk-DAD{border-color:#3d9a50;background:#3d9a5022} select.spk-MUM{border-color:#9b59d0;background:#9b59d022}
select.spk-OTHER{border-color:#d97706;background:#d9770622} select.spk-BOTH{border-color:#0d9488;background:#0d948822}
textarea.txt{flex:1;min-width:240px;font-size:17px;line-height:1.45;padding:10px 12px;border-radius:10px;border:1.5px solid var(--border);background:var(--bg);color:var(--fg);resize:vertical;font-family:inherit}
textarea.txt:focus,select:focus{outline:2.5px solid var(--acc);outline-offset:1px}
.side{font-size:12.5px;color:var(--muted);line-height:1.6;border-top:1px dashed var(--border);padding-top:8px;margin-top:8px;display:grid;gap:3px}
.side b{color:var(--fg)} .sung{font-size:13px;color:var(--muted);display:flex;gap:4px;align-items:center;cursor:pointer}
.actions{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0;align-items:center} .actions button{background:var(--acc);color:var(--accfg);border-color:var(--acc)}
.actions button#rst{background:var(--card);color:var(--fg);border-color:var(--border)}
#prog{font-weight:800;font-size:15px} .hint{font-size:13px;color:var(--muted);max-width:66em;line-height:1.55}
pre#out{white-space:pre-wrap;font-family:var(--mono);font-size:11px;max-height:300px;overflow:auto;border:1px solid var(--border);border-radius:var(--rad);padding:10px}
</style></head><body>
<h1>Bluey ear-check</h1>
<p class="sub">Listen to each clip, fix the words, and give every line a speaker.
The side notes show what the tools heard at that moment — where they disagree with
the subtitle draft, listen extra carefully. When you are done, download the corrected
JSON per clip and hand it back (or it can be imported for you). Until this pass is
done, published scores stay labelled provisional.</p>
<div class="topbar">
<div class="tabs" id="tabs"></div>
<div id="audiobox"></div>
<div class="progbar"><div id="progfill"></div></div>
<div class="actions"><span id="prog"></span>
<button id="dl">⬇ Download corrected reference.json</button>
<button id="cp">Copy JSON</button>
<button id="rst">Reset this clip</button></div>
</div>
<p class="hint">Tip: click a segment time to jump the player there. Speakers to use:
BLUEY, BINGO, DAD, MUM, OTHER, BOTH, UNKNOWN. Tick “sung” for song/scat lines.
Edit the line in the box — spelling and word changes here are the hand-check.</p>
<div id="segs"></div>
<pre id="out" hidden></pre>
<script>
const DATA = __DATA_JSON__;
const SPEAKERS = ["BLUEY","BINGO","DAD","MUM","CLERK","CUSTOMER","OTHER","BOTH","UNKNOWN"];
let cur = 0, edits = {};
function fmt(t){const m=Math.floor(t/60),s=Math.floor(t%60);return m+":"+(s<10?"0":"")+s;}
function clipState(c){
  if(!edits[c.id]) edits[c.id]=c.reference.segments.map(s=>({speaker:s.speaker||"",sung:!!s.sung,text:s.text}));
  return edits[c.id];
}
function render(){
  const c=DATA[cur], box=document.getElementById("segs"); box.innerHTML="";
  const ab=document.getElementById("audiobox");
  if(c.audio_b64){ ab.innerHTML=`<audio id="player" controls preload="none" src="data:audio/wav;base64,${c.audio_b64}"></audio>`; }
  else { ab.innerHTML=`<div class="filepick">No embedded audio on this copy. Choose the clip audio file (<code>${c.wav_file_name}</code>) from where you have it mounted/copied: <input type="file" id="wavpick" accept="audio/*,.wav,.mp3,.m4a"></div>`;
    document.getElementById("wavpick").addEventListener("change",e=>{const f=e.target.files[0]; if(f){ab.innerHTML=`<audio id="player" controls src="${URL.createObjectURL(f)}"></audio>`; wirePlayer(c);}}); }
  wirePlayer(c);
  const st=clipState(c);
  c.reference.segments.forEach((s,i)=>{
    const d=document.createElement("div"); d.className="seg"; d.id="seg"+i;
    const sideHtml=Object.entries(c.side||{}).map(([name,list])=>{
      const hits=list.filter(x=>x.start < s.end && x.end > s.start).map(x=>x.text).filter(Boolean);
      return hits.length?`<div><b>${name}:</b> ${hits.map(h=>{const t=h.length>220?h.slice(0,220)+"…":h; return t.replace(/</g,"&lt;");}).join(" · ")}</div>`:"";
    }).join("");
    d.innerHTML=`<div class="time" data-t="${s.start}"><b>${fmt(s.start)}</b>–${fmt(s.end)}</div>
    <div><div class="row">
      <select data-i="${i}" class="spk ${st[i].speaker?('spk-'+st[i].speaker):''}">${["",...SPEAKERS].map(x=>`<option ${x===(st[i].speaker||"")?"selected":""} value="${x}">${x||"— speaker? —"}</option>`).join("")}</select>
      <label class="sung"><input type="checkbox" class="sungck" data-i="${i}" ${st[i].sung?"checked":""}> sung</label>
    </div>
    <textarea class="txt" data-i="${i}" rows="2">${(st[i].text||"").replace(/&/g,"&amp;").replace(/</g,"&lt;")}</textarea>
    ${sideHtml?`<div class="side">${sideHtml}</div>`:""}</div>`;
    box.appendChild(d);
  });
  box.querySelectorAll(".spk").forEach(el=>el.addEventListener("change",e=>{st[+e.target.dataset.i].speaker=e.target.value; e.target.className="spk "+(e.target.value?("spk-"+e.target.value):""); prog(c);}));
  box.querySelectorAll(".sungck").forEach(el=>el.addEventListener("change",e=>{st[+e.target.dataset.i].sung=e.target.checked;}));
  box.querySelectorAll(".txt").forEach(el=>el.addEventListener("input",e=>{st[+e.target.dataset.i].text=e.target.value;}));
  box.querySelectorAll(".time").forEach(el=>el.addEventListener("click",()=>{const p=document.getElementById("player"); if(p){p.currentTime=+el.dataset.t; p.play();}}));
  prog(c);
  document.querySelectorAll("#tabs button").forEach((b,j)=>b.classList.toggle("on",j===cur));
}
function wirePlayer(c){
  const p=document.getElementById("player"); if(!p) return;
  p.ontimeupdate=()=>{ c.reference.segments.forEach((s,i)=>{ const el=document.getElementById("seg"+i); if(el) el.classList.toggle("active", p.currentTime>=s.start && p.currentTime<s.end); }); };
}
function prog(c){ const st=clipState(c); const n=st.filter(x=>x.speaker).length; document.getElementById("prog").textContent=`${c.label}: ${n}/${st.length} lines have a speaker`; const f=document.getElementById("progfill"); if(f) f.style.width=(st.length?Math.round(100*n/st.length):0)+"%"; }
function buildJSON(){
  const c=DATA[cur], st=clipState(c);
  const ref=JSON.parse(JSON.stringify(c.reference));
  ref.segments=c.reference.segments.map((s,i)=>({...s, speaker: st[i].speaker||null, sung: !!st[i].sung, text: st[i].text}));
  ref.kind="bluey-hand-checked";
  ref.checked_by="owner ear-check via T3 ear-check interface "+new Date().toISOString().slice(0,10);
  ref.checked_on=new Date().toISOString().slice(0,10);
  ref.ear_checked=true;
  delete ref.checked_by_pending;
  return ref;
}
document.getElementById("tabs").innerHTML=DATA.map((c,i)=>`<button data-i="${i}">${c.label}</button>`).join("");
document.querySelectorAll("#tabs button").forEach(b=>b.addEventListener("click",()=>{cur=+b.dataset.i; render();}));
document.getElementById("dl").addEventListener("click",()=>{
  const ref=buildJSON(); const blob=new Blob([JSON.stringify(ref,null,2)],{type:"application/json"});
  const a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=`${DATA[cur].id}-clip-01-reference.json`; a.click();
});
document.getElementById("cp").addEventListener("click",async()=>{
  const txt=JSON.stringify(buildJSON(),null,2); const out=document.getElementById("out"); out.hidden=false; out.textContent=txt;
  try{ await navigator.clipboard.writeText(txt); }catch(e){}
});
document.getElementById("rst").addEventListener("click",()=>{ delete edits[DATA[cur].id]; render(); });
render();
</script></body></html>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "tools", "earcheck.html"))
    args = ap.parse_args()
    build(args.out)
